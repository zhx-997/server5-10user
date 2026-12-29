from pathlib import Path
import json
import math

import numpy as np
import skia as sk

from plate import INK, MID, RULE, PALE, PAPER, Plate, clamp, count, cue, ease, matrix, matrix_picture, num, step, word


NAMES = ("overview","command","bridge","loader","sram","decode","pages","array","writer","status",
         "activation","projection","recognition")
LENGTH = (30,8,8,10,8,10,10,10,10,8,8,10,10)
TITLES = (
    "从寄存器写入到整层结果返回", "蜂鸟 E203 发出启动指令", "控制桥切换总线请求源",
    "从 GPIO 分包接收数据", "共享 SRAM 的读写应答", "四路码流还原输入矩阵",
    "双页缓冲与分组预取", "四行十六列并行点积", "按行写回完整矩阵", "从末笔应答到处理器确认",
    "从 SRAM 读回矩阵并恢复数值", "第二线性层与残差连接", "从分类向量到识别结果",
)


class Trace:
    def __init__(self):
        with np.load(Path(__file__).with_name("trace.npz"),allow_pickle=False) as f:
            for name in f.files:
                setattr(self,name,f[name].astype(np.int64))
        self.act=self.gpio[self.gpio[:,2]==1,0]
        self.ack=self.gpio[self.gpio[:,2]==0,0]
        self.counts=np.diff(np.r_[0,self.ends])
        self.totals=np.cumsum(self.x[:4,:,None]*self.w[None,:,:16],axis=1)+self.b[None,None,:16]
        self.sums=np.r_[self.b[0],self.totals[0,:,0]]
        self.bits=np.unpackbits(self.codes.astype("<u4").view("u1"),axis=1,bitorder="little")
        self.offsets=np.cumsum(self.widths,axis=1)-self.widths
        self.writes=self.dma[self.dma[:,1]==1]
        self.prefetch=self.dma[(self.dma[:,1]==0)&(self.dma[:,2]==1)]
        self.total=int(self.store[-1,0])
        self.pic_y=matrix_picture(np.sqrt(np.abs(self.y)/np.max(np.abs(self.y))))
        self.pic_x=matrix_picture(np.abs(self.x)/np.max(np.abs(self.x)))
        self.clock=np.arange(44992)
        self.events=[self.load[:,0],self.read[:,0],self.operand.ravel(),self.store[:,0]]
        self.windows=[]
        for times in self.events:
            cuts=np.split(times,np.nonzero(np.diff(times)>32)[0]+1)
            self.windows.append([(int(row[0]),int(row[-1])) for row in cuts])
        if not (self.total==44971 and int(self.launch[0,2])==0x052322c2 and
                int(self.sums[-1])==2637310 and int(self.y[0,0])==40):
            raise ValueError("Unexpected task")
        with np.load(Path(__file__).with_name("recognition.npz"),allow_pickle=False) as data:
            self.host={name:data[name] for name in data.files}
        self.recognition=json.loads(Path(__file__).with_name("recognition.json").read_bytes())
        self.maps={}
        for name in ("gelu","fc2","hidden"):
            values=np.abs(self.host[name])
            self.maps[name]=matrix_picture(np.sqrt(values/values.max()))
        head=self.host
        summands=head["gelu"][0].astype("f8")*head["fc2_kernel"][:,0]
        self.projection_sum=head["fc2_bias"][0]+np.r_[0.,np.cumsum(summands)]
        if abs(self.projection_sum[-1]-self.host["fc2"][0,0])>2.e-6:
            raise ValueError("FC2 sum")


class Scene(Plate):
    def __init__(self,canvas,book,data,index,seconds):
        super().__init__(canvas,book)
        self.d=data
        self.index=index
        self.t=seconds
        self.length=LENGTH[index]

    def draw(self):
        getattr(self,NAMES[self.index])()

    def title(self,c):
        self.head(TITLES[self.index],f"Stream72     /     150 MHz     /     T = {int(c):05d}",self.index or None)

    def close(self,parts,caption,times=None):
        self.footer(self.t,self.length,parts,caption,times)

    def node(self,x,y,n,title,sub,focus,live):
        w,h=280,99
        self.rect(x-w/2,y-h/2,w,h,INK if focus else PAPER,INK if live or focus else 95,
                  3 if live else 2)
        self.badge(x-w/2+14,y-h/2+9,n,not focus,17)
        self.text(x,y-18,title,32,"strong",PAPER if focus else INK,limit=232)
        self.mono(x,y+23,sub,25,gray=PAPER if focus else 68,limit=254)
        if live and not focus:
            self.line(x-w/2+5,y+h/2-6,x+w/2-5,y+h/2-6,3.6)

    def overview(self):
        t,d=self.t,self.d
        if t>=22:
            self.after_sram(t-22)
            return
        c=int(cue(t,(0,1),(.6,1),(2,45),(2.45,53),(3.1,54),(3.8,62),(4.5,87),
                  (7.0,10280),(7.65,10286),(10.1,16335),(11.6,17954),(16.2,34990),
                  (18.8,44175),(19.9,44971),(20.5,44975),(21.25,44981),(21.6,44991)))
        self.title(c)
        nw,nr,nc,ny=(count(ev,c) for ev in d.events)
        packet=count(d.release,c)
        group=count(d.compute,c)-1
        focus=next(i for until,i in ((53,1),(55,2),(10280,3),(10477,4),(15474,5),
                                      (16335,6),(17954,7),(18941,8),(19799,6),(34993,7),
                                      (44972,8),(50000,9)) if c<until)
        ready=c>=int(d.release[0])
        read_window=any(a<=c<=b for a,b in d.windows[1])
        write_window=any(a<=c<=b for a,b in d.windows[3])
        calc=group>=0 and c<=d.result[group,-1]
        ytop,ybottom=243,496
        a,b,k,h=190,596,1004,1410
        p=t*.97
        # The return routes stay fixed while transactions overlap below them.
        top=[(h,192),(h,142),(1002,142)]
        ret=[(598,142),(a,142),(a,192)]
        self.flow(top,p, c>=44971,True)
        self.flow(ret,p+.46, c>=44974,True)
        self.text(1202,130,"末笔写应答",24,"cn",INK if c>=44971 else MID,back=True)
        self.text(390,130,"轮询返回",24,"cn",INK if c>=44974 else MID,back=True)
        self.rect(598,113,404,58,INK if focus==9 else PAPER,INK,2)
        self.badge(621,142,9,focus!=9,16)
        self.text(727,141,"任务状态",28,"strong",PAPER if focus==9 else INK)
        self.mono(902,142,"busy = "+str(int(54<=c<=44974)),26,gray=PAPER if focus==9 else INK)
        for x,x1,label,active in ((a,b,"sw",c<=54),(b,k,"启动",53<=c<80),(k,h,"装载写",62<=c<=34990)):
            self.flow([(x+141,ytop),(x1-141,ytop)],p,active)
            self.text((x+x1)/2,ytop-28,label,27,"i" if label=="sw" else "cn",INK if active else MID)
        self.flow([(h+43,293),(h+43,445)],p,read_window)
        self.text(h+17,368,"读",28,"cn",INK if read_window else MID,align="right")
        self.flow([(a,446),(a,366),(h-67,366),(h-67,293)],p*.56,write_window,n=3)
        self.text(770,339,"经同一条 32 位系统总线写回 Y",27,"cn",INK if write_window else MID,back=True)
        for x,x1,label,active in ((h,k,"X, W, b",read_window),(k,b,"读数",calc),(b,a,"结果",write_window)):
            self.flow([(x-141,ybottom),(x1+141,ybottom)],p+.25,active)
            self.text((x+x1)/2,ybottom-28,label,26,"i" if label[0]=="X" else "cn",INK if active else MID)
        self.node(a,ytop,1,"蜂鸟 E203","sw a0, 0(s2)",focus==1,c<=53 or c>=44981)
        self.node(b,ytop,2,"控制桥",word(d.launch[0,2]),focus==2,c>=53 and c<44975)
        self.node(k,ytop,3,"GPIO 装载器",f"{packet:02} / 17  packets",focus==3,55<=c<34993)
        self.node(h,ytop,4,"共享 SRAM","512 KiB",focus==4,62<=c<=44971)
        self.node(h,ybottom,5,"四路解码",f"{num(nr)} / 6,932",focus==5,read_window)
        self.node(k,ybottom,6,"双页缓冲","W, Y     A / B" if group<0 else f"W, Y    page {'AB'[group%2]}",focus==6,calc)
        self.node(b,ybottom,7,"乘加阵列","4 × 16  MAC" if group<0 else f"4 × 16    g = {group:02}",focus==7,calc)
        self.node(a,ybottom,8,"结果写回",f"{num(ny)} / 12,672",focus==8,write_window)
        # Common time scale. A trace band groups neighboring requests, not bus occupancy.
        x0=195; span=1040
        def xpos(v):
            return x0+v/d.total*span
        for tick in (0,10000,20000,30000,40000,44971):
            self.line(xpos(tick),579,xpos(tick),702,1.2,200)
            self.text(xpos(tick),720,num(tick),23,"r",MID)
        for i,(label,n) in enumerate(zip(("装载写","取数读","阵列取数","结果写"),(nw,nr,nc,ny))):
            y=594+i*31
            self.text(151,y,label,23,"cn",align="right")
            self.line(x0,y,x0+span,y,1,213)
            for start,end in d.windows[i]:
                xa,xb=xpos(start),xpos(end)
                self.rect(xa,y-7,max(1,xb-xa),14,223)
                self.rect(xa,y-7,min(xb,xpos(c))-xa,14,INK)
            self.text(1517,y,num(n),26,"m",align="right")
            self.text(1541,y,"次" if i==2 else "字",21,"cn",MID)
        self.cursor(xpos(min(d.total,c)),577,700)
        if c<53:
            caption="固件选取第 2 层参数，将启动字写入 0xA0080000"
        elif c<62:
            caption="控制桥接收整字写入，DMA 开始访问 GPIO 和共享存储器"
        elif not ready:
            caption="第一个包携带输入 X，校验通过并收到全部写应答后才能取数"
        elif c<16335:
            caption="输入包已就绪，四路解码与后续参数装载同时进行"
        elif c<17954:
            caption="阵列计算第 0 组，另一页预取第 1 组权重"
        elif c<34993:
            caption="阵列计算当前组，总线依次写回上一组、预取下一组"
        elif c<44175:
            caption="17 个包已全部接收，阵列继续处理剩余列组"
        elif c<44971:
            caption="最后一组结果按行写回，每两个 INT16 元素合成一个字"
        elif c<44981:
            caption="第 44,971 周期收到末笔写应答，整层计时结束"
        else:
            caption="处理器已读到空闲状态。整层写回 12,672 字，用时 299.81 μs"
        self.close(("处理器发令","分包装载","取数与计算","写回与应答"),caption,(3.8,3.85,11.15,3.2))

    def after_sram(self,u):
        d=self.d
        self.head("从共享存储器到关键词输出","KWT-1    /    Host    /    Sample 02")
        self.text(800,163,"第 2 层 FC1 的结果由测试台读出，后续运算在主机上执行",31,"cn")
        centers=(282,800,1318)
        for j,(x,topic) in enumerate(zip(centers,("读回与激活","第二线性层与残差","后续编码与分类"))):
            self.badge(x-167,246,10+j,True,21)
            self.text(x+15,246,topic,32,"strong")
        for x in (527,1045):
            self.flow([(x-33,411),(x+62,411)],u*.82,1.7<=u<=4.5 if x==527 else u>=4.4)
        self.bracket(71,321,417,180)
        matrix(self.g,d.pic_y,80,326,399,170)
        pos=ease(step(u,.2,1.98))
        self.g.save()
        self.g.clipRect(sk.Rect.MakeXYWH(80,326,399*pos,170))
        matrix(self.g,d.maps["gelu"],80,326,399,170)
        self.g.restore()
        self.cursor(80+399*pos,312,507)
        self.mono(281,557,"99 × 256",31)
        self.text(281,618,"F11 → GELU",30,"r")
        for j,name in enumerate(("fc2","hidden")):
            x=624+j*223
            self.bracket(x-7,300,147,217)
            self.rect(x,305,133,207,PALE)
            self.g.save()
            self.g.clipRect(sk.Rect.MakeXYWH(x,305,133*step(u,2+1.2*j,3.1+1.2*j),207))
            matrix(self.g,d.maps[name],x,305,133,207)
            self.g.restore()
            self.mono(x+66,557,"99 × 64",26)
            self.text(x+66,618,"FC2" if j==0 else "层归一化",27,"cn")
        self.text(803,411,"+",47,"r")
        self.text(803,309,"X",30,"i")
        self.arrow(803,332,803,383)
        scores=np.asarray(d.recognition["runs"]["one"]["softmax"])
        best=scores.argmax()
        state=d.host["cls"]
        n=min(11,2+int(10*step(u,4.3,6.35)))
        for row in range(10):
            y=301+row*23
            self.mono(1157,y+9,f"{row+2:02d}",20,gray=MID)
            if row+2<=n and u>=4.25:
                for k,item in enumerate(state[row+3]):
                    self.rect(1185+k*5,y,5.04,18,round(127-item*115/np.max(np.abs(state))),aa=False)
            else:
                self.line(1185,y+9,1505,y+9,1.4,208)
        self.text(1327,557,"CLS    1 × 64",27,"m")
        if u>=6.35:
            self.text(1327,618,f"{d.recognition['classes'][best].upper()}    {scores[best]:.2%}",44,"b")
        else:
            self.text(1327,618,"分类头   64 → 12",28,"cn")
        self.line(67,677,1533,677,1.4,RULE)
        self.text(800,709,"矩阵灰度表示幅值，分类向量的浅色与深色分别表示负值与正值",23,"cn",MID)
        comments=("测试台按地址顺序读回 12,672 个字，拆成 25,344 个有符号整数",
                  "GELU 之后，第二线性层把每行 256 项投影为 64 项，再加入残差并归一化",
                  "后续九层依次更新分类向量，分类头读取最后一层的第 0 行",
                  "样本 2 的十二个类别中，yes 得分最高，与标签一致")
        self.footer(u,8,("恢复数值","投影与归一化","后续编码","关键词输出"),
                    comments[sum(u>=v for v in (2,4.3,6.35))],(2,2.3,2.05,1.65))

    def waveform(self,cycle,start,end,rows,top,spacing,x0=319,width=1190):
        slots=np.arange(start,end+1)
        dx=width/len(slots)
        bottom=top+spacing*(len(rows)-1)+19
        for i,value in enumerate(slots):
            x=x0+dx*i
            self.line(x,top-32,x,bottom,1.5,212)
            self.text(x+dx/2,top-67,num(value),min(24,dx*.41),"r",MID,limit=dx-4)
        self.line(x0+width,top-32,x0+width,bottom,1.5,212)
        for i,(name,values) in enumerate(rows):
            y=top+i*spacing
            self.mono(x0-25,y-11,name,26,align="right")
        x=x0+dx*(cycle-start+.5)
        if cycle<=end:
            self.rect(x-dx*.46,top-33,dx*.92,bottom-top+34,233)
        for i,(name,values) in enumerate(rows):
            self.signal(x0,top+i*spacing,dx,values,spacing*.5)
        if cycle>end:
            return
        self.cursor(x,top-36,bottom)
        self.rect(x-dx*.5,top-88,dx,40,INK)
        self.text(x,top-68,num(cycle),24,"b",PAPER,limit=dx-5)

    def command(self):
        t,d=self.t,self.d
        cycle=int(cue(t,(0,1),(2,30),(4,42),(6,47),(7.05,53)))
        self.title(cycle)
        addr,cmd=map(int,d.launch[0,1:3])
        self.mono(74,182,"PC  0x800000EC",31,gray=MID,align="left")
        self.mono(73,261,"sw a0, 0(s2)",49,align="left")
        self.text(76,334,"指令编码   0x00A92023",28,"cn",MID,"left")
        for j,(register,value,on) in enumerate((("s2",addr,t<2 or t>5.6),("a0",cmd,t>=2))):
            y=203+j*112
            self.rect(523,y-40,388,80,INK if on else PAPER,INK,2)
            self.mono(577,y,register,36,gray=PAPER if on else INK)
            self.line(633,y-40,633,y+40,1.4,PAPER if on else INK)
            self.mono(769,y,word(value),36,gray=PAPER if on else INK)
            self.flow([(911,y),(1175,y)],t*.85+j*.25,t>=5.6)
            self.text(1044,y-29,("地址","启动字")[j],26)
        self.rect(1176,158,352,202,INK if cycle==53 else PAPER,INK,2.2)
        for dy,label,sz,face in ((203,"控制寄存器",35,"strong"),(264,"fc1_bridge",28,"m"),
                                  (313,"launch = "+str(int(cycle==53)),27,"m")):
            self.text(1352,dy,label,sz,face,PAPER if cycle==53 else INK)
        self.line(73,415,1527,415,1.4,167)
        self.text(75,464,"启动字的位段",30,"strong",align="left")
        self.mono(1526,464,word(cmd),34,align="right")
        start,dx=80,45
        for cell in range(32):
            x=start+cell*dx
            value=(cmd>>(31-cell))&1
            glow=(2<=t<4 and 8<=cell<20) or (4<=t<5.6 and 20<=cell<26) or t>=5.6 and cell>=30
            self.rect(x,574,dx,57,INK if glow else PAPER,INK,1.45)
            self.text(x+dx/2,602,str(value),31,"m",PAPER if glow else INK)
        fields=[(0,8,"字间隔","5 个周期"),(8,12,"量化移位","2  /  3  /  2"),
                (20,4,"层号","2"),(24,2,"模式","11"),(26,4,"保留","0"),(30,2,"启动","2")]
        for startbit,n,name,value in fields:
            x=start+dx*(startbit+n/2)
            self.text(x,537,name,28,"cn")
            self.line(start+dx*startbit,560,start+dx*startbit,646,2)
            self.text(x,679,value,31,"strong" if startbit==0 else "m")
        self.line(1520,560,1520,646,2)
        msg=("s2 指向控制寄存器，a0 保存本次任务的启动字",
             "移位参数从高位到低位依次为输出 2、权重 3、输入 2",
             "层号为 2，位 7 和位 6 分别启用分组取数与定速传输",
             "第 53 个周期，控制桥接收地址和数据，发出启动脉冲")
        self.close(("寄存器寻址","移位参数","层号与模式","写入启动字"),msg[sum(t>=a for a in (2,4,5.6))],(2,2,1.6,2.4))

    def bridge(self):
        t=self.t
        c=round(cue(t,(0,50),(1.6,53),(2.65,54),(4.05,55),(5.8,58),(6.6,59),(7.65,61)))
        active=c>=54
        self.title(c)
        self.block(76,186,237,110,"处理器","E203",not active)
        self.block(76,363,237,110,"传输控制","fc1_engine",active)
        self.block(534,154,342,111,"本地控制寄存器","0xA0080000",c in (53,58,59))
        self.flow([(313,214),(534,214)],t*.8,c in (52,53,57,58))
        self.text(423,184,"写入" if c<56 else "轮询",25)
        self.flow([(534,249),(422,249),(422,319),(194,319),(194,297)],t, c in (54,59),True)
        self.mono(355,351,"busy",24)
        self.flow([(705,265),(705,326),(512,326),(512,387),(314,387)],t*.85,53<=c<=54)
        self.mono(603,304,"launch",25)
        for i,(name,port) in enumerate((("外设接口","GPIO / PPI"),("系统总线","SRAM / ICB"))):
            y=194+222*i
            self.block(1252,y-49,274,100,name,port,(c>=55 and i==0))
            self.wire([(980,y-67),(1101,y-41),(1101,y+41),(980,y+67),(980,y-67)],2.4)
            self.text(1035,y,"MUX",29,"b")
            self.mono(995,y-33,"0",21)
            self.mono(995,y+34,"1",21)
            self.flow([(1101,y),(1252,y)],t, c>=55 if i==0 else False)
        self.flow([(313,190),(375,190),(375,125),(922,125),(922,161),(980,161)],t,not active)
        self.flow([(313,277),(479,277),(479,282),(922,282),(922,382),(980,382)],t+.4,not active)
        self.flow([(313,432),(903,432),(903,228),(980,228)],t*.84,active)
        self.flow([(313,460),(858,460),(858,450),(980,450)],t*.84+.5,active)
        self.text(694,394,"active = "+str(int(active)),29,"m",back=True)
        ticks=np.arange(50,62)
        self.waveform(c,50,61,[("launch",ticks==self.d.launch[0,0]),("active",ticks>=self.d.start[0,0]),
                              ("ctl_read",np.isin(ticks,self.d.poll[:,0])),
                              ("local_reply",np.isin(ticks,self.d.reply[:,0]))],587,40)
        msg=("空闲时，处理器可以使用外设接口和系统存储端口",
             "控制桥在第 53 个周期接受启动字，下一周期置忙",
             "DMA 接管两条通路，处理器仍能读取本地控制寄存器",
             "第 58 个周期发起轮询，第 59 个周期读到 busy = 1")
        self.close(("处理器访问","启动握手","切换请求源","状态轮询"),msg[sum(t>=a for a in (1.5,3.4,5.65))],(1.5,1.9,2.25,2.35))

    def loader(self):
        t,d=self.t,self.d
        c=round(cue(t,(0,55),(1.6,90),(3.9,10277),(4.5,10279),(5,10280),
                    (6,11880),(6.6,11882),(9.45,34993)))
        self.title(c)
        done=count(d.release,c)
        p=min(done,16)
        if done==1 and c<10286:
            p=0
        if done==2 and c<11887:
            p=1
        j=max(0,count(d.load[:,0],c)-1)
        _,addr,value=d.load[j]
        checked=c>=d.check[p,0]
        flush=c>=d.release[p]
        self.block(73,169,273,106,"GPIOA","32 bit")
        self.block(604,169,333,106,"待写寄存器","pending",c>=62 and not checked)
        self.block(1198,169,324,106,"共享 SRAM","512 KiB")
        self.flow([(346,222),(604,222)],t*1.25,not checked)
        self.flow([(937,222),(1198,222)],t*1.25+.47,c>=62 and not checked)
        self.mono(476,184,word(value) if c>=62 else "X[0]",25)
        self.mono(1068,184,word(addr),25)
        self.wire([(473,222),(473,382),(604,382)],2.2,INK,False,13)
        self.dot(473,222,5)
        self.block(604,331,333,102,"循环左移与异或","ROL 5    XOR",checked,28)
        self.flow([(937,382),(1198,382)],t,checked)
        self.text(1066,349,"核对校验字",23)
        self.block(1198,331,324,102,"数据包可读" if flush else "等待写应答" if checked else "接收中",
                   word(d.check[p,1]) if checked else f"{int(d.counts[p])} words",flush,28)
        self.flow([(1360,433),(1360,470),(209,470),(209,433)],t*.53,0<done<17,True,n=2)
        self.block(73,331,273,102,"GPIOB[4]",f"{count(d.ack,c):02} / 33  ACK")
        self.text(767,469,"包间应答",25,"cn",back=True)
        self.text(76,534,"有效载荷",28,"strong",align="left")
        self.text(1524,534,f"{num(count(d.load[:,0],c))}  /  6,932  words",30,"r",align="right")
        x0=76; unit=1448/len(d.load)
        last=0
        for i,end in enumerate(d.ends):
            x=x0+unit*last
            w=(end-last)*unit-3
            frac=clamp((count(d.load[:,0],c)-last)/(end-last))
            self.bar(x,573,w,62,frac,"X" if i==0 else str(i-1),31 if i==0 else 26,"b")
            if i==p and not flush:
                self.tip(x+w*.5,566,math.pi/2,14)
            last=end
        split=x0+d.ends[0]*unit
        self.dimension(x0,split-3,663,"X  ·  2,043",26)
        self.dimension(split,1521,663,"W + b  ·  4,889",26)
        self.text(799,711,"1 个输入包  +  16 个参数包，每包另附一个校验字",26)
        idx=sum(t>=a for a in (1.6,3.9,6.6))
        msg=("每包首字通过 GPIOB 应答，包内后续数据每 5 个周期到达一个字",
             "每收到一个有效字，将校验值循环左移 5 位，再与数据异或",
             "校验通过后仍要等写应答收齐，前两个包依次在第 10,280 和 11,882 周期放行",
             "共接收 6,932 个有效字和 17 个校验字，只有有效字写入共享 SRAM")
        self.close(("首字握手","定速接收","整包校验","分组放行"),msg[idx],(1.6,2.3,2.7,3.4))

    def sram(self):
        t,d=self.t,self.d
        c=round(cue(t,(0,10284),(.9,10285),(1.6,10286),(2.65,10287),(3.45,10288),
                    (4.55,10291),(5.3,10292),(6.25,10293),(7.2,10294),(8,10295)))
        self.title(c)
        self.text(800,146,"输入包已放行，参数包仍在装载",32,"strong")
        commands=np.array([d.read[0],d.read[1],d.load[d.ends[0]],d.read[2]])
        which=commands[max(0,count(commands[:,0],c)-1)]
        if c in (10285,10290,10295):
            which=d.read[count(d.read[:,0],c)]
        is_load=which[1]>=0xa0005000
        returning=c in d.read[:2,0]+1
        self.block(65,200,257,91,"读入 X","fc1_reader",not is_load and c>=10285,27)
        self.block(65,355,257,91,"装载 W","fc1_loader",is_load,27)
        self.flow([(322,245),(411,245),(411,293),(500,293)],t,not is_load and c>=10285)
        self.flow([(322,401),(411,401),(411,357),(500,357)],t,is_load)
        self.block(500,257,276,137,"请求仲裁","fc1_engine")
        self.block(1209,246,315,152,"单端口 SRAM","512 KiB",c in d.load[:,0] or c in d.read[:,0])
        self.flow([(776,294),(1209,294)],t*.81,c in (10285,10286,10290,10291,10293,10295))
        self.mono(990,261,word(which[1]),29)
        self.text(990,219,"写地址" if is_load else "读地址",25,"cn",MID)
        self.flow([(1209,356),(776,356)],t*.88,returning or (is_load and c==10293),True)
        reply="写应答" if c==10293 else "返回控制桥" if c in (10288,10294) else "空闲" if c in (10284,10289) else "等待读应答"
        self.text(991,396,word(which[2]) if returning else reply,
                  26,"m" if returning else "cn",INK if returning else MID)
        ticks=np.arange(10284,10296)
        rd=np.isin(ticks,d.read[:,0])
        wr=np.isin(ticks,d.load[:,0])
        self.waveform(c,10284,10295,[("SRAM read",rd),("SRAM write",wr),
                        ("SRAM response",np.isin(ticks,d.read[:,0]+1)|wr),
                        ("ICB return",np.isin(ticks,d.read[:,0]+2)|np.isin(ticks,d.load[:,0]+1))],
                        563,46,286,1230)
        msg=("读端与装载器复用同一个 32 位系统存储端口",
             "第 10,286 周期读取 X 的首个长度字，SRAM 在下一周期返回 505",
             "第 10,291 周期发出第二笔读请求，随后读出输入流的编码参数",
             "第 10,293 周期写入首个权重长度字，SRAM 在写入当周期应答")
        self.close(("端口仲裁","首次读取","连续取数","写入应答"),msg[sum(t>=a for a in (1.45,3.98,5.82))],
                   (1.45,2.53,1.84,2.18))

    def decode(self):
        t,d=self.t,self.d
        index=round(cue(t,(0,0),(1.55,0),(3.6,2),(6.1,9),(9.2,24)))
        c=int(d.x_emit[0,index])
        self.title(c)
        self.text(70,152,"第 0 列的压缩码流",34,"strong",align="left")
        self.text(70,204,"低位在左，黑底标出本次消费的位",24,"cn",MID,"left")
        self.text(844,152,"恢复定点值",32,"strong")
        self.text(844,204,"左移 2 位",25,"cn",MID)
        self.text(1127,152,"写入 X",32,"strong")
        self.text(1381,152,"矩阵位置",32,"strong")
        self.line(668,119,668,688,1.3,182)
        phase=t*1.18
        for lane in range(4):
            y=285+lane*108
            x=124
            self.mono(67,y,f"S{lane}",30,align="left")
            offset=d.offsets[lane,index]
            width=d.widths[lane,index]
            for j,bit in enumerate(d.bits[lane,offset:offset+20]):
                on=j<width
                self.rect(x+25*j,y-22,25,44,INK if on else PAPER,110,1.2)
                self.mono(x+25*j+12.5,y,bit,24,gray=PAPER if on else 114)
            self.text(x,y+43,f"bit {offset}   /   {width} bits",22,"m",MID,"left")
            self.flow([(633,y),(716,y)],phase+.12*lane)
            row=index*4+lane
            value=int(d.x[row,0]) if row<99 else 0
            prev=int(d.x[row-4,0]) if row>=4 else 0
            absolute=bool(np.all(d.bits[lane,offset:offset+4]))
            term=value//4 if absolute else (value-prev)//4
            if absolute:
                self.mono(848,y,term,30)
                self.text(848,y+43,"直接编码",23,"cn",MID)
            else:
                self.mono(848,y,f"{prev//4} {'+' if term>=0 else '−'} {abs(term)}",28,limit=246)
                self.text(848,y+43,"前值与残差相加",22,"cn",MID)
            self.flow([(975,y),(1033,y)],phase+.32)
            self.text(1125,y,value if row<99 else "补零",32,"mb" if row<99 else "cn")
            self.mono(1125,y+43,f"X[{row},0]" if row<99 else "mask",22,gray=MID)
        self.bracket(1036,242,178,446)
        x,y,w,h=1256,231,255,395
        matrix(self.g,d.pic_x,x,y,w,h)
        self.bracket(x-8,y-6,w+16,h+12)
        yp=y+h*index*4/99
        rh=min(h/99*4,y+h-yp)
        self.rect(x-3,yp,w+6,rh,None,PAPER,6)
        self.rect(x-3,yp,w+6,rh,None,INK,2.8)
        self.tip(x-10,yp+rh/2,0,18)
        self.text(1384,667,"99 × 64",31,"r")
        self.text(1384,704,"灰度表示绝对值",21,"cn",MID)
        msg=("四个解码器各维护一个位游标，码长随输入变化",
             "每路独立解码，普通码累加残差，转义码直接给出原值",
             "四路同时就绪后，一次写入同一列的四个相邻行",
             "第 25 批只剩三行有效输入，最后一路补零并屏蔽写入")
        self.close(("定位码字","解码残差","四路并写","尾行屏蔽"),msg[sum(t>=a for a in (2.2,4.95,9.1))],
                   (2.2,2.75,4.15,.9))

    def pages(self):
        t,d=self.t,self.d
        c=round(cue(t,(0,16335),(.65,16335),(2.05,17948),(4.5,18940),
                    (6.8,19797),(7.15,19799),(9.7,21607)))
        self.title(c)
        group=count(d.compute,c)-1
        page=group%2
        rd=next((int(r[3]) for r in d.prefetch if r[0]<=c<=r[5]),-1)
        wr=next((int(r[3]) for r in d.writes if r[0]<=c<=r[5]),-1)
        running=c<=d.result[group,-1]
        self.text(434,151,"权重页",30,"strong")
        self.text(1166,151,"结果页",30,"strong")
        self.block(640,249,320,159,"乘加阵列" if running else "等待传输",f"group {group}",running,33)
        self.block(58,265,175,120,"预取","DMA read",rd>=0)
        self.block(1367,265,175,120,"写回","DMA write",wr>=0)
        for j in (0,1):
            y=246+154*j
            busy=page==j and running
            pre=rd>=0 and rd%2==j
            back=wr>=0 and wr%2==j
            other=group-1
            loaded=d.prefetch[(d.prefetch[:,0]<=c)&(d.prefetch[:,3]%2==j)]
            wg=int(loaded[-1,3]) if len(loaded) else -1
            yg=group if page==j else other
            tag="AB"[j]
            self.block(332,y-52,204,104,f"W · {tag}",f"g = {wg}" if wg>=0 else "—",pre)
            self.block(1064,y-52,204,104,f"Y · {tag}",f"g = {yg}" if yg>=0 else "—",back)
            self.flow([(233,306+38*j),(277,306+38*j),(277,y),(332,y)],t,pre)
            self.flow([(536,y),(589,y),(589,294+67*j),(640,294+67*j)],t+.4,busy)
            self.flow([(960,294+67*j),(1010,294+67*j),(1010,y),(1064,y)],t+.6,
                      busy and c>=d.result[group,0])
            self.flow([(1268,y),(1323,y),(1323,306+38*j),(1367,306+38*j)],t+.23,back)
        self.text(800,473,"两个 DMA 操作分时使用同一端口",25,"cn",MID)
        x0=247; span=1252
        def u(value):
            return x0+span*(value-16335)/(21607-16335)
        for i,(name,intervals,idx) in enumerate((
              ("阵列计算",[(d.compute[q],d.result[q,-1],q) for q in range(3)],0),
              ("写回上一组",[(r[0],r[5],r[3]) for r in d.writes[:2]],1),
              ("预取下一组",[(r[0],r[5],r[3]) for r in d.prefetch[1:4]],2))):
            y=536+i*58
            self.text(220,y+18,name,25,"cn",align="right")
            self.line(x0,y+18,x0+span,y+18,1.3,198)
            for a,b,n in intervals:
                x=u(a);w=u(b)-x-2
                self.bar(x,y,w,38,(u(c)-x)/w,f"g = {n}",23,"m")
        for v in (16335,17948,18941,19799,20797,21607):
            self.line(u(v),693,u(v),701,1.6)
            self.text(u(v),717,num(v),24,"r",MID)
        self.cursor(u(c),518,694)
        msg=("第 0 组使用 A 页计算，B 页同时接收第 1 组权重",
             "第 1 组从 B 页取数，DMA 将第 0 组结果从 A 页写回",
             "写回结束后，同一个端口转去预取第 2 组权重",
             "计算与传输均结束后切换页，第 2 组从 A 页取数")
        self.close(("首次预取","写回上一组","读取下一组","换页"),msg[sum(t>=a for a in (2.05,4.5,7.15))],
                   (2.05,2.45,2.65,2.85))

    def array(self):
        t,d=self.t,self.d
        c=round(cue(t,(0,16337),(1.05,16341),(1.9,16342),(6.55,16401),
                    (7.22,16404),(8.48,16408),(9.75,16411)))
        self.title(c)
        n=count(d.multiply,c)
        k=max(n-1,0)
        self.text(542,148,"16 列权重并行输入",32,"strong")
        self.text(522,204,f"k = {k}     /     W[k, 0] = {num(d.w[k,0])}",28,"m")
        self.line(982,129,982,615,1.25,163)
        self.text(1269,149,"第 0 行、第 0 列的部分和",30,"strong")
        self.text(1269,211,num(d.sums[n]),42,"mb")
        x0=225; dx=45; y0=332; dy=60
        values=d.totals[:,k,:] if n else np.tile(d.b[:16],(4,1))
        for j,v in enumerate(d.w[k,:16]):
            x=x0+j*dx
            self.arrow(x,260,x,302,1.9,95,tip=11)
            self.text(x,241,j,22,"r",MID)
            if c<=16404:
                self.packet([(x,259),(x,296)],(t*1.9)%1,4.3)
        for r in range(4):
            y=y0+dy*r
            self.mono(134,y,num(d.x[r,k]),25,align="right")
            self.arrow(144,y,196,y,2,83,tip=11)
            if c<=16404:
                self.packet([(149,y),(191,y)],(t*1.9)%1,4.5)
            for j in range(16):
                v=values[r,j]
                x=x0+dx*j
                self.rect(x-18.5,y-19,37,38,PAPER,INK if j==r==0 else 144,1.6)
                r0=3.2+13*(abs(v)/245526549)**.4
                self.dot(x,y,r0,INK if v>=0 else PAPER,INK,1.75)
        self.rect(x0-22,y0-23,44,46,None,INK,3)
        self.text(95,250,"X[:, k]",26,"m")
        self.dot(238,582,9,INK)
        self.text(259,582,"正",25,align="left")
        self.dot(341,582,9,PAPER,INK,2)
        self.text(361,582,"负",25,align="left")
        self.text(454,582,"圆越大，部分和的绝对值越大",25,"cn",MID,"left")
        def pos(i):
            return (1107+409*i/64,375-abs(27.)*d.sums[i]/1e6)
        for v in (-6,-3,0,3):
            y=375-v*27
            self.line(1107,y,1516,y,1.6,75 if v==0 else 206)
            self.text(1087,y,v,24,"r",align="right")
        self.text(1070,263,"× 10⁶",24,"r")
        self.line(1107,276,1107,568,1.7)
        self.line(1107,568,1516,568,1.7)
        for i in (0,16,32,48,64):
            self.text(1107+409*i/64,591,i,23,"r")
        self.text(1310,627,"已累加的乘积数",23,"cn",MID)
        if n:
            self.wire([pos(i) for i in range(n+1)],3.1)
        self.dot(*pos(n),6.2)
        self.line(62,649,1538,649,1.4,RULE)
        if c>=16408:
            self.text(800,696,"2,637,310  /  65,536     →     40                Y[0, 0] = 40",36,"m")
        elif n:
            self.text(800,696,f"{num(d.sums[n-1])}  +  ({num(d.x[0,k])}) × ({num(d.w[k,0])})  =  {num(d.sums[n])}",34,"m")
        else:
            self.text(800,696,"A[0, 0]  =  b[0]  =  −3,102,018",35,"m")
        msg=("同一项 k 对应 4 个输入和 16 个权重，广播给 64 个乘加单元",
             "第一个乘积到达时加入偏置，右图逐项累加第一个输出的乘积",
             "第 64 个乘积到达后，流水线合并 40 位累加器的分段进位",
             "按最接近值舍入，等距时取偶数。首个结果为 40，保留 11 位小数")
        self.close(("广播操作数","连续乘加","合并进位","舍入与饱和"),msg[sum(t>=a for a in (1.05,7.2,8.5))],
                   (1.05,6.15,1.3,1.5))

    def output_map(self,written,x,y,w,h):
        self.rect(x,y,w,h,242)
        pic=self.d.pic_y
        panel,left=divmod(written,792)
        row,pair=divmod(left,8)
        cursor=x+w*panel/16
        def show(a,b,sx,sy):
            if sx<=0 or sy<=0:
                return
            self.g.save()
            self.g.clipRect(sk.Rect.MakeXYWH(float(a),float(b),float(sx),float(sy)))
            matrix(self.g,pic,x,y,w,h)
            self.g.restore()
        show(x,y,cursor-x,h)
        show(cursor,y,w/16,h*row/99)
        show(cursor,y+h*row/99,w*pair/128,h/99)
        for i in range(1,16):
            self.line(x+w*i/16,y,x+w*i/16,y+h,1.1,207)
        if panel<16:
            self.rect(cursor,y,w/16,h,None,INK,2.6)
            self.line(cursor,y+h*row/99,cursor+w/16,y+h*row/99,5,INK)
        self.bracket(x-12,y-5,w+24,h+10,9)

    def writer(self):
        t,d=self.t,self.d
        c=round(cue(t,(0,17953),(1.35,17953),(2,17954),(3.25,17954),(4.38,17962),
                    (4.87,17964),(6.05,18940),(6.55,19805),(9.32,44971)))
        self.title(c)
        nw=count(d.store[:,0],c)
        j=max(0,nw-1)
        at_sram,addr,value=d.store[j]
        row,offset=divmod(int(addr)-0xa0018000,512)
        group,pair=divmod(offset//4,8)
        col=16*group+2*pair
        self.text(482,156,"完整输出矩阵 Y",33,"strong")
        self.text(482,207,f"{num(nw)}  /  12,672     words",29,"r")
        self.output_map(nw,91,260,787,306)
        self.dimension(91,878,609,"256 columns",28)
        self.text(484,667,"16 个列组，每组覆盖 99 行、16 列",27)
        self.line(931,133,931,693,1.4,165)
        self.text(1233,155,"相邻两列合并为一个字",30,"strong")
        for i,x in enumerate((1094,1381)):
            column=col+1-i
            entry=int(d.y[row,column])
            self.mono(x,223,f"Y[{row},{column}]",27)
            self.text(x,278,num(entry),38,"b")
            self.arrow(x,309,x,361,2.4,INK,tip=12)
            self.rect(x-143,362,286,77,INK if i==1 else PAPER,INK,2.3)
            self.text(x,398,f"{entry&65535:04X}",40,"m",PAPER if i else INK)
            self.text(x,469,("高 16 位","低 16 位")[i],25)
        self.text(1235,532,word(value),40,"mb")
        self.mono(1234,592,word(addr),35)
        self.text(1094,649,"总线桥送出",25,"cn",MID)
        self.text(1381,649,"存储器应答",25,"cn",MID)
        self.mono(1094,692,"T = "+num(d.bridge_store[j]),27)
        self.mono(1381,692,"T = "+num(at_sram),27,gray=MID if c<at_sram else INK)
        msg=("首个字的低半字为 40，高半字为 9。第 17,953 周期由总线桥送出",
             "第 17,954 周期，首个结果字写入地址 0xA0018000",
             "组内每行写 8 个字，下一行的首地址增加 512 字节",
             "完成 99 行后转到下一列组，最终写回全部 25,344 个元素")
        self.close(("高低半字","首地址写入","跨行寻址","整层写回"),msg[sum(t>=a for a in (1.75,4,6.15))],
                   (1.75,2.25,2.15,3.85))

    def status(self):
        t,d=self.t,self.d
        c=round(cue(t,(0,44968),(1.48,44971),(2.17,44972),(3.5,44974),
                    (4.19,44975),(5.37,44980),(6,44981),(7.5,44991)))
        self.title(c)
        points=(191,597,1003,1409)
        times=(int(d.store[-1,0]),int(d.retire_store[-1]),int(d.done[0,0]),int(d.reply[-1,0]))
        for j,(x,title,sub,arrive) in enumerate(zip(points,
                ("共享 SRAM","写回器","任务控制","处理器"),
                ("0xFFBC0A78","fc1_writer","fc1_engine","E203"),times)):
            self.block(x-132,171,264,118,title,sub,c>=arrive and (j==3 or c<times[j+1]))
            self.mono(x,333,"T = "+num(arrive),27)
            if j<3:
                self.flow([(x+132,230),(x+274,230)],t*.82,arrive<=c<=times[j+1],True)
                self.text(x+203,194,("应答","排空","轮询")[j],26)
        slots=np.arange(44968,44982)
        signals=[("SRAM rsp",np.isin(slots,d.store[:,0])),("DMA rsp",np.isin(slots,d.retire_store)),
                 ("busy",slots<=d.done[0,0]),("CPU poll",np.isin(slots,d.poll[:,0])),
                 ("CPU reply",np.isin(slots,d.reply[:,0]))]
        self.waveform(c,44968,44981,signals,466,43,228,1286)
        if c>44981:
            self.text(800,699,"busy = 0      /      status = 0      →      GPIOB[10]",31,"m")
        else:
            self.text(800,699,"44,971 cycles    /    150 MHz    =    299.81 μs",33,"r")
        msg=("最后一个结果字在第 44,971 周期得到 SRAM 写应答，性能计时止于此处",
             "应答再经译码器返回，写回器排空，计算控制器报告完成",
             "第 44,974 周期的轮询仍读到忙，第 44,981 周期处理器读到空闲",
             "处理器在第 44,991 周期向 GPIOB 写入 0x400，通知发送端")
        self.close(("末笔写应答","应答返回","读取空闲","通知发送端"),msg[sum(t>=a for a in (1.95,3.78,6.43))],
                   (1.95,1.83,2.65,1.57))

    def activation(self):
        t,d=self.t,self.d
        self.head(TITLES[10],"KWT-1    /    Host    /    Layer 02",10)
        # Pick complete adjacent pairs from row zero, including negative samples.
        j=int(cue(t,(0,0),(2.45,0),(4.2,6),(5.65,12),(6.05,14),(7.3,26)))
        j=2*(j//2)
        x=d.y[0,j:j+2].astype(float)/2048
        z=d.host["gelu"][0,j:j+2]
        self.text(382,155,"从共享存储器读出的一个字",31,"strong")
        self.mono(386,216,f"{word(d.store[j//2 if j<16 else 792+(j//2-8),2])}",36)
        for a,xx in enumerate((230,546)):
            lane=1-a
            value=int(d.y[0,j+lane])
            self.mono(xx,275,"[31:16]" if a==0 else "[15:0]",25,gray=MID)
            self.rect(xx-158,306,316,76,INK if lane==0 else PAPER,INK,2.2)
            self.mono(xx,344,f"{value&65535:04X}",40,gray=PAPER if a else INK)
            self.mono(xx,423,f"Y[0,{j+lane}] = {value}",27,limit=302)
            self.flow([(xx,453),(xx,520)],t*.63,True)
            self.text(xx+79,484,"÷ 2048",25,"r")
            self.mono(xx,560,f"{x[lane]:+.8f}",32)
            self.text(xx,633,"GELU",26,"i")
            self.mono(xx,683,f"{z[lane]:+.7f}",31)
        self.line(774,122,774,713,1.25,RULE)
        self.text(1175,156,"高斯误差线性单元",30,"strong")
        self.text(1175,215,"GELU(x) = x Φ(x)",32,"i")
        def pos(v,q):
            return (1160+v*94,586-q*91)
        self.arrow(828,586,1514,586,1.7)
        self.arrow(1160,686,1160,245,1.7)
        for k in (-3,-2,-1,1,2,3):
            self.line(1160+94*k,581,1160+94*k,590,1.6)
            self.text(1160+94*k,633,str(k),23,"r")
        for k in (1,2,3):
            self.line(1154,586-91*k,1166,586-91*k,1.6)
            self.text(1136,586-91*k,k,23,"r")
        self.text(1514,610,"x",24,"i")
        v=np.linspace(-3.46,3.42,251)
        self.wire([pos(s,.5*s*(1+math.erf(s/math.sqrt(2)))) for s in v],3.)
        if abs(x[1]-x[0])*94<18:
            # The two real samples would share a pixel near the origin.
            # Keep their location on the full curve and expand the interval.
            center=float(x.mean())
            half=max(float(np.ptp(x))*.86,.001)
            x0,x1=center-half,center+half
            def gelu(a):
                return .5*a*(1+math.erf(a/math.sqrt(2)))
            z0,z1=gelu(x0),gelu(x1)
            def inset(a,b):
                return 839+231*(a-x0)/(x1-x0),445-117*(b-z0)/(z1-z0)
            p,q=pos(center,float(z.mean()))
            self.rect(p-12,q-12,24,24,None,INK,2)
            self.wire([(p-12,q-12),(1085,474)],1.35,118,True)
            self.text(955,275,"局部放大",25,"strong")
            self.rect(820,307,268,156,PAPER,INK,1.8)
            self.wire([inset(v,gelu(v)) for v in np.linspace(x0,x1,48)],2.1)
            for i in (1,0):
                a,b=inset(x[i],z[i])
                self.line(a,b,a,462,1.6,MID,True)
                self.dot(a,b,9 if i else 6,PAPER if i else INK,INK,2)
            self.mono(820,490,f"{x0:.5f}",21,align="left")
            self.mono(1088,490,f"{x1:.5f}",21,align="right")
        else:
            for i in (1,0):
                p,q=pos(x[i],z[i])
                self.line(p,q,p,586,1.7,100,True)
                self.dot(p,q,9 if i else 6,PAPER if i else INK,INK,2)
        self.dot(1010,684,6,INK)
        self.text(1067,683,"低半字",24)
        self.dot(1260,684,8,PAPER,INK,2)
        self.text(1319,683,"高半字",24)
        captions=("处理器确认完成后，仿真程序按地址顺序读回 12,672 个字",
                  "低半字 40 对应 0.01953125，高半字 9 对应约 0.00439453",
                  "先按有符号整数解释每个半字，再除以 2,048",
                  "软件模型逐元素应用 GELU，矩阵仍为 99 行、256 列")
        self.close(("读取结果","拆分半字","恢复实数","非线性变换"),
                   captions[sum(t>=k for k in (1.15,2.5,5.4))],(1.15,1.35,2.9,2.6))

    def projection(self):
        t,d=self.t,self.d
        a=d.host
        self.head(TITLES[11],"KWT-1    /    Host    /    Layer 02",11)
        k=int(round(256*ease(step(t,.3,4.7))))
        self.text(294,168,"GELU 输出",30,"strong")
        self.text(870,168,"第二线性层",30,"strong")
        self.text(1409,168,"归一化输出",30,"strong")
        for key,x,w,label in (("gelu",76,438,"99 × 256"),("fc2",799,142,"99 × 64"),
                              ("hidden",1340,142,"99 × 64")):
            self.rect(x,231,w,186,PALE)
            frac={"gelu":1.,"fc2":step(t,3.4,5.2),"hidden":step(t,7.1,9.1)}[key]
            self.g.save()
            self.g.clipRect(sk.Rect.MakeXYWH(x,231,w*frac,186))
            matrix(self.g,d.maps[key],x,231,w,186)
            self.g.restore()
            self.bracket(x-7,227,w+14,194)
            self.text(x+w/2,456,label,29,"r")
        self.cursor(76+438*k/256,223,423)
        self.flow([(525,323),(785,323)],t*.82,t<5.2,n=2)
        self.text(654,278,"256 项点积",26)
        self.text(654,364,"权重 256 × 64",25,"cn")
        self.flow([(951,323),(1061,323)],t,4.6<=t<=7.25)
        self.dot(1086,323,24,INK if 4.6<=t<=7.25 else PAPER,INK,2.1)
        self.text(1086,322,"+",36,"r",PAPER if 4.6<=t<=7.25 else INK)
        self.flow([(1086,201),(1086,298)],t,4.6<=t<=7.25)
        self.text(1086,168,"残差输入 X",27,"strong")
        self.flow([(1111,323),(1327,323)],t,6.84<=t,n=2)
        self.text(1220,280,"层归一化",25)
        self.line(66,500,1534,500,1.5,RULE)
        if t<5.2:
            self.text(75,555,"第 0 行、第 0 列",27,"strong",align="left")
            self.mono(75,610,f"k = {k:3d} / 256",30,align="left")
            self.mono(75,668,f"FC2  {d.projection_sum[k]:+.7f}",30,align="left")
            self.line(520,607,1522,607,1.4,159)
            self.line(520,522,520,692,1.4)
            xy=[(520+3.88*i,607-425*y) for i,y in enumerate(d.projection_sum)]
            if k>0:
                self.wire(xy[:k+1],2.7)
            self.dot(*xy[k],6)
            for i in (0,64,128,192,256):
                self.text(520+i*3.88,714,i,22,"r",MID)
            for tick in (-.15,0,.15):
                self.text(507,607-425*tick,f"{tick:g}",23,"r",MID,"right")
        else:
            self.text(800,562,"第 0 行、第 0 列的残差加法",29,"strong")
            self.mono(800,619,f"{a['x'][0,0]:.7f}  +  {a['fc2'][0,0]:.7f}  =  {a['residual'][0,0]:.7f}",35)
            self.text(800,693,f"按该行全部 64 项归一化，再做仿射变换，首项为 {a['hidden'][0,0]:.7f}",28,"cn")
        captions=("第二线性层的每个输出通道都读取 256 项激活值",
                  "每行从 256 项投影为 64 项，恢复与残差输入相同的宽度",
                  "第二线性层的输出与本层 FC1 的输入逐元素相加",
                  "第 2 层输出为 99 × 64，继续作为第 3 层的输入")
        self.close(("逐项点积","降维","残差相加","层归一化"),
                   captions[sum(t>=k for k in (3.4,5.2,7.1))],(3.4,1.8,1.9,2.9))

    def recognition(self):
        t,d=self.t,self.d
        self.head(TITLES[12],"KWT-1    /    Host    /    12 classes",12)
        state=d.host["cls"]
        layer=min(11,2+int(10*step(t,.25,4.65)))
        row=d.recognition["runs"]["one"]
        labels=d.recognition["classes"]
        scores=np.asarray(row["softmax"])
        best=int(scores.argmax())
        self.text(414,163,"各编码器输出中的分类向量",31,"strong")
        self.text(414,210,"第 0 行     /     64 个分量",24,"cn",MID)
        for j in range(2,12):
            y=261+(j-2)*39
            self.mono(95,y+13,f"{j:02d}",23,gray=INK if j<=layer else 154)
            if j>layer:
                self.line(138,y+13,738,y+13,1.1,214)
                continue
            for k,entry in enumerate(state[j+1]):
                g=round(130-entry*116/np.max(np.abs(state)))
                self.rect(139+k*9.33,y,9.4,27,g,aa=False)
            if j==layer:
                self.rect(134,y-4,607,35,None,INK,2.25)
                self.tip(122,y+13,0,10)
        self.text(419,682,"浅色为负，深色为正。各行使用同一灰度标尺",24,"cn",MID)
        self.line(791,129,791,716,1.5,RULE)
        self.text(1171,164,"12 类输出",31,"strong")
        self.text(1171,207,"Softmax",26,"i",MID)
        for i,value in enumerate(scores):
            y=252+31*i
            self.mono(982,y,labels[i].strip("_"),23,gray=INK if i==best else MID,align="right")
            self.line(1004,y,1394,y,1.25,207)
            if t>=5.55+.105*i:
                self.rect(1004,y-8,390*value,16,INK if i==best else 94)
                self.text(1522,y,f"{value:.2%}",26,"b" if i==best else "r",align="right")
        if t<4.6:
            self.text(1170,678,f"第 {layer} 层",32,"strong")
        elif t<6.95:
            self.mono(1170,678,"[CLS]    1 × 64    →    1 × 12",28)
        else:
            self.text(1170,674,f"{labels[best].upper()}     {scores[best]:.4%}",46,"b")
        captions=("后续 9 层依次接收前一层输出，左图记录每层第 0 行",
                  "分类头只读取最后一层的分类向量，输出 12 个原始分数",
                  "对 12 个分数做 Softmax，最高分对应模型预测的关键词",
                  "样本 2 的识别结果为 yes，与验证集标签一致")
        self.close(("后续编码器","读取分类向量","计算类别分数","识别结果"),
                   captions[sum(t>=k for k in (4.6,5.55,6.95))],(4.6,.95,1.4,3.05))
