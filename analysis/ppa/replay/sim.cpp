// Two-state, zero-delay parallel replay. Bit k of each word is task k.
// Inputs and reference outputs are separate. Constants, clocks and reset
// are explicit. The only behavioral state models are flops and sync RAMs.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;
using Word = uint32_t;
constexpr int tasks = 24;
constexpr Word all = (1u<<tasks)-1;
void check(bool ok, string why) { if (!ok) throw runtime_error(why); }

struct Group {
    int op;
    vector<int> code;
};
struct Plan {
    vector<Group> groups;
    void load(istream& f) {
        int count; f>>count;
        groups.resize(count);
        for (auto& g: groups) {
            int n,stride;
            f>>g.op>>n>>stride;
            g.code.resize(n*stride);
            for (auto& k: g.code) f>>k;
        }
    }
    void eval(Word* v) const {
        for (auto& group: groups) {
            auto p=group.code.data(), end=p+group.code.size();
            switch (group.op) {
#include "ops.inc"
                default: throw runtime_error("unsupported logic");
            }
        }
    }
};

struct Edge {
    struct FF { int d,rn,sn,q,qn; };
    vector<FF> flops;
    vector<Word> next;
    void load(istream& f, Word* v) {
        int count; f>>count; flops.resize(count); next.resize(count);
        for (auto& ff: flops) {
            f>>ff.d>>ff.rn>>ff.sn>>ff.q>>ff.qn;
            v[ff.qn]=~0u;
        }
    }
    void sample(const Word* v) {
        for (size_t i=0;i<flops.size();i++) {
            auto ff=flops[i];
            next[i]=(v[ff.d] & v[ff.rn]) | ~v[ff.sn];
        }
    }
    void commit(Word* v) {
        for (size_t i=0;i<flops.size();i++) {
            v[flops[i].q]=next[i];
            v[flops[i].qn]=~next[i];
        }
    }
};
struct Memory {
    int depth,w,ce,we;
    vector<int> addr,wd,mask,q;
    vector<uint64_t> mem;
    void load(istream& f) {
        f>>depth>>w>>ce>>we;
        check(has_single_bit(unsigned(depth)) && w<=64,"SRAM shape");
        addr.resize(countr_zero(unsigned(depth)));
        wd.resize(w); mask.resize(w); q.resize(w);
        for (auto p:{&addr,&wd,&mask,&q}) for (auto& x:*p) f>>x;
        mem.resize(depth*tasks);
    }
    void tick(Word* v,Word live) {
        Word active=v[ce]&live;
        while (active) {
            int k=countr_zero(active);
            active &= active-1;
            Word bit=1u<<k;
            int a=0;
            for (int i=int(addr.size())-1;i>=0;i--) a=a*2+((v[addr[i]]>>k)&1);
            auto& m=mem[k*depth+a];
            if (v[we]&bit) {
                uint64_t d=0,sel=0;
                for (int i=w-1;i>=0;i--) {
                    d=d*2+((v[wd[i]]>>k)&1);
                    sel=sel*2+((v[mask[i]]>>k)&1);
                }
                m=(m&~sel)|(d&sel);
            } else {
                for (int i=0;i<w;i++) v[q[i]]=(v[q[i]]&~bit)|(((m>>i)&1u)<<k);
            }
        }
    }
};

struct Bus {
    string name;
    int offset;
    vector<int> bits;
};
struct Bundle {
    vector<Bus> fields;
    vector<Word> values;
    int width=0;
    void add(string name, int n, istream& f) {
        Bus b{name,width,vector<int>(n)};
        for (auto& i:b.bits) f>>i;
        fields.push_back(b);
        width+=n;
    }
    void load(string top, string suffix, const vector<int>& lengths) {
        values.assign(width * *max_element(lengths.begin(),lengths.end()),0);
        for (int s=0;s<2;s++) {
            string path=string(s?"base-":"worst-")+top+suffix+".samples";
            ifstream f(path);
            check(bool(f),path);
            int l,c,k=s*12,prev=-1;
            string hex;
            while (f>>l>>c>>hex) {
                if (l<0 || l>=12 || !(l==prev || l==prev+1)) throw runtime_error("layer order");
                if (l!=prev) { prev=l; k=s*12+l; }
                if (c>=lengths[k]) continue; // finishing firmware is outside the task
                if (c!=seen[k]++ || int(hex.size())!=(width+3)/4) throw runtime_error("trace framing "+path);
                Word* dst=&values[c*width];
                int pos=width-1;
                for (auto it=hex.rbegin();it!=hex.rend();++it) {
                    int d=(*it>='0' && *it<='9') ? *it-'0' : ((*it|32)-'a'+10);
                    if (d<0 || d>15) throw runtime_error("non-binary sample");
                    for (int j=0;j<4 && pos>=0;j++,pos--) dst[pos]|=((d>>j)&1u)<<k;
                }
            }
        }
        for (int k=0;k<tasks;k++) check(seen[k]==lengths[k],"short trace");
    }
    int seen[tasks]={};
    void drive(Word* v,int t) const {
        for (auto& b:fields)
            for (int j=0;j<int(b.bits.size());j++)
                v[b.bits[j]]=values[t*width+b.offset+b.bits.size()-1-j];
    }
};

// Compare the protocol, ignoring payload bits only outside valid transfers.
struct Oracle {
    map<string,int> net;
    uint64_t reads=0,writes=0,requests=0;
    void attach(const Bundle& b) {
        for (auto& f:b.fields) net[f.name]=f.bits[0];
    }
    void verify(const Bundle& out, const Word* v,int t,Word live) {
        auto pin=[&](const char* n){return v[net.at(n)];};
        if (net.count("nice_icb_cmd_valid")) {
            auto fire=live & pin("nice_icb_cmd_valid") & pin("nice_icb_cmd_ready");
            reads+=popcount(fire&pin("nice_icb_cmd_read"));
            writes+=popcount(fire&~pin("nice_icb_cmd_read"));
            requests+=popcount(live & pin("nice_req_valid") & pin("nice_req_ready"));
        }
        for (auto& b:out.fields) {
            auto& n=b.name;
            Word mask=live;
            if (n=="nice_rsp_rdat" || n=="nice_rsp_err") mask&=pin("nice_rsp_valid");
            if (n.starts_with("nice_icb_cmd_") && n!="nice_icb_cmd_valid") {
                mask&=pin("nice_icb_cmd_valid");
                if (n=="nice_icb_cmd_wdata") mask&=~pin("nice_icb_cmd_read");
            }
            if (n=="rsp_rdata" || n=="rsp_err") mask&=pin("rsp_valid");
            if (n=="host_result" || n=="host_err") mask&=pin("host_rsp");
            if (n=="cpu_result" || n=="cpu_err") mask&=pin("cpu_rsp");
            if (n=="host_ready") mask&=pin("host_valid");
            if (n=="cpu_ready") mask&=pin("cpu_valid");
            if (n=="bus_addr" || n=="bus_read" || n=="bus_data" || n=="bus_mask") {
                mask&=pin("bus_valid");
                if (n=="bus_data" || n=="bus_mask") mask&=~pin("bus_read");
            }
            for (int j=0;j<int(b.bits.size());j++) {
                Word ref=out.values[t*out.width+b.offset+b.bits.size()-1-j];
                Word wrong=(v[b.bits[j]]^ref)&mask;
                if (wrong) {
                    cerr<<"MISMATCH "<<n<<"["<<j<<"] task="<<countr_zero(wrong)
                        <<" cycle="<<t<<" ref="<<hex<<(ref&mask)<<" gate="<<(v[b.bits[j]]&mask)<<dec<<endl;
                    throw runtime_error("oracle mismatch");
                }
            }
        }
    }
};

int main(int argc,char** argv) {
    check(argc==2,"supply top");
    string top=argv[1];
    ifstream f("circuit.txt");
    f.exceptions(ios::badbit|ios::failbit);
    int count,n;
    f>>count>>n;
    vector<int> clocks(n);
    for (int& c:clocks) f>>c;
    vector<Word> state(count),previous(count),ones(count),edges(count);
    auto v=state.data();
    v[1]=~0u;
    Edge pos,neg;
    pos.load(f,v); neg.load(f,v);
    f>>n;
    vector<Memory> memories(n);
    for (auto& m:memories) m.load(f);
    Plan early,full;
    early.load(f); full.load(f);
    ifstream io("io.txt");
    string direction,name;
    Bundle in,out;
    while (io>>direction>>name>>n) (direction=="input"?in:out).add(name,n,io);
    Oracle oracle;
    oracle.attach(in); oracle.attach(out);
    vector<int> lengths(tasks);
    ifstream times("lengths.txt");
    int total=0;
    for (auto& l:lengths) {times>>l; total+=l;}
    check(total==3181541,"wrong number of cycles");
    in.load(top,"",lengths); out.load(top,"_out",lengths);
    cout<<"REPLAY "<<top<<" inputs="<<in.width<<" outputs="<<out.width<<" cycles="<<total<<endl;
    auto warm_tick=[&]() {
        early.eval(v); neg.sample(v); neg.commit(v);
        full.eval(v); pos.sample(v);
        for (auto& m:memories) m.tick(v,all);
        pos.commit(v);
    };
    for (int t=0;t<4;t++) warm_tick();
    if (top!="kwt_nice_core") {
        if (top=="kwt_shared_sram") {
            // Firmware and host keep the previous task's ticket in mailbox
            // words 0 and 1. Recreate it through the mapped write port.
            for (int word=0;word<2;word++) {
                for (auto& b:in.fields) for (int j=0;j<int(b.bits.size());j++) {
                    Word value=0;
                    for (int k=0;k<tasks;k++) {
                        Word data=0;
                        if (b.name=="cmd_valid" || b.name=="rsp_ready" || b.name=="rst_n") data=1;
                        if (b.name=="cmd_addr") data=0xa0000000u+4*word;
                        if (b.name=="cmd_wmask") data=15;
                        if (b.name=="cmd_wdata") data=k%12;
                        value|=((data>>j)&1u)<<k;
                    }
                    v[b.bits[j]]=value;
                }
                warm_tick();
            }
            v[oracle.net.at("cmd_valid")]=0;
            warm_tick();
        }
        Bundle pre;
        pre.fields=in.fields;
        pre.width=in.width;
        pre.load(top,"_warm",vector<int>(tasks,128));
        for (int t=0;t<128;t++) {
            pre.drive(v,t);
            warm_tick();
        }
    }
    int cycles=0;
    for (int t=0;t<*max_element(lengths.begin(),lengths.end());t++) {
        Word live=0;
        for (int k=0;k<tasks;k++) if (t<lengths[k]) live|=1u<<k;
        cycles+=popcount(live);
        in.drive(v,t);
        early.eval(v); neg.sample(v); neg.commit(v);
        full.eval(v);
        oracle.verify(out,v,t,live);
        // One settled sample per cycle. Each bit position is a distinct
        // task; masking the shorter tasks prevents synthetic transitions.
        for (int i=0;i<count;i++) {
            Word a=v[i]&live;
            ones[i]+=popcount(a);
            if (t) edges[i]+=popcount((previous[i]^a)&live);
            previous[i]=a;
        }
        pos.sample(v);
        for (auto& m:memories) m.tick(v,live);
        pos.commit(v);
        if ((t+1)%20000==0) cout<<"REPLAY_STEP "<<t+1<<" cycles="<<cycles<<endl;
    }
    check(cycles==total,"cycle count");
    if (top=="kwt_nice_core") {
        cout<<"NICE requests="<<oracle.requests<<" reads="<<oracle.reads<<" writes="<<oracle.writes<<endl;
        check(oracle.requests==24 && oracle.reads==161710 && oracle.writes==304128,"transaction totals");
    }
    ofstream counters("counts.txt");
    for (int i=0;i<count;i++) counters<<ones[i]<<' '<<edges[i]<<'\n';
    ofstream ck("clock.txt");
    for (int bit:clocks) ck<<bit<<'\n';
    cout<<"REPLAY_PASS "<<top<<" tasks="<<tasks<<" cycles="<<cycles<<endl;
}
