#version 330
in vec3 position;
in vec3 n;
in vec3 local;
flat in vec3 dim;
flat in vec2 info;
out vec4 pixel;
uniform sampler2D dieMap;
uniform sampler2D coreMap;
uniform sampler2D highMap;
uniform sampler2D colMap;
uniform sampler2DShadow shadeMap;
uniform mat4 lightVP;
uniform vec3 eye;
uniform vec4 core;
uniform vec4 column0;
uniform vec4 marks;
uniform vec4 clockState;
uniform int view;
uniform float phase;
uniform float clock;
uniform vec4 pages;

const vec3 gold=vec3(1.,.63,.18);
const vec3 ice=vec3(.37,.91,1.);
const vec3 axes=vec3(.085,.28,.42);
const vec3 sun=vec3(-.415,-.334,.846);

float soft(float x, float s) { return exp(-x*x/s); }

float shadow(vec3 p) {
    vec3 samplePos=(lightVP*vec4(p,1.)).xyz*.5+.5;
    float total=0.;
    for (int j=-1;j<=1;++j)
        for (int i=-1;i<=1;++i)
            total+=texture(shadeMap,vec3(samplePos.xy+vec2(i,j)*.00058,samplePos.z-.000055));
    return total/9.;
}

vec3 beveled(vec3 f,vec3 delta,float radius) {
    // Round the shading normal near the edges without altering metal extents.
    vec3 weight=1.-smoothstep(vec3(0.),vec3(radius),delta);
    return normalize(1.48*f+weight*(1.-abs(f))*sign(local-.5));
}

float strip(vec3 r, vec3 axis, float width) {
    return soft(dot(axis,r)-.23,width);
}

vec3 conductor(vec3 v,vec3 delta) {
    int level=int(info.x+.5);
    bool via=(level%2!=0);
    bool hot=info.y>.5;
    float dist=min(dim.x,min(dim.y,dim.z));
    vec3 normal=beveled(n,delta,min(.028,dist*.18));
    vec3 ref=reflect(-v,normal);
    vec3 metal=vec3(.16,.28,.39);
    if(level==0) metal=vec3(.12,.18,.29);
    if(level==2) metal=vec3(.52,.28,.51);
    if(level==4) metal=vec3(.14,.58,.72);
    if(level==6) metal=vec3(.64,.72,.77);
    if(level==8) metal=vec3(.27,.53,.89);
    if(level==10) metal=vec3(.56,.71,.77);
    if(via) metal=vec3(.87,.51,.25);
    if(hot) metal=vec3(1.,.62,.12);
    float beam=strip(ref,normalize(vec3(.45,.86,.425)),.018)
                  +.83*strip(ref,normalize(vec3(-.71,-.2,.67)),.0018)
                  +.47*strip(ref,normalize(vec3(-.08,-.85,.5)),.012);
    float isLit=shadow(position+normal*.001);
    float ao=.55+.45*clamp(position.z/1.95,0.,1.);
    float cosine=max(0.,dot(normalize(sun),normal));
    float f=pow(1.-abs(dot(v,normal)),4.);
    float narrow=pow(max(dot(normalize(v+sun),normal),0.),62.);
    float lobe=soft(dot(ref,vec3(.63,-.48,.61))-.55,.06);
    vec3 shade=metal*(.36+.59*cosine+.12*lobe)*(.6+.4*isLit)*ao;
    shade+=vec3(.35,.52,.73)*(.20*beam+.23*f)*(.43+.57*isLit);
    shade+=vec3(.57,.75,1.)*(.4*narrow+.85*pow(beam/2.,5.));
    if(hot) {
        float progress=(view==1 ? position.x/22.+.5 :
                       (position.x+max(position.y,0.)+11.)/19.);
        float pulse=soft(progress-phase,.018);
        shade=mix(shade,vec3(1.,.44,.058)*(.58+.28*cosine),.6);
        shade+=vec3(.36,.57,.44)*pulse+gold*.14+vec3(.65,.46,.22)*beam*.38;
    }
    return shade;
}

vec3 litho(vec2 uv) {
    vec3 native=texture(dieMap,uv).rgb;
    vec2 b=(position.xy-core.xy)/core.zw;
    vec2 c=(position.xy-column0.xy)/column0.zw;
    vec3 bridge=texture(coreMap,b).rgb;
    vec3 column=texture(colMap,c).rgb;
    if(all(greaterThanEqual(b,vec2(0.))) && all(lessThanEqual(b,vec2(1.))))
        native=mix(native,bridge,.9);
    if(all(greaterThanEqual(c,vec2(0.))) && all(lessThanEqual(c,vec2(1.))))
        native=mix(native,column,.86);
    return native;
}

vec3 systemView(vec3 v,vec3 delta) {
    vec2 uv=position.xy/3480.;
    vec3 ref=reflect(-v,n);
    float streak=strip(ref,normalize(vec3(-.54,.80,.56)),.022);
    float key=soft(uv.x+.6*uv.y-.72-.24*sin(clock*.47),.026);
    float d=min(delta.x,delta.y);
    float aa=max(fwidth(position.x)+fwidth(position.y),.35);
    int type=int(info.x+.5);
    float index=info.y;
    vec3 top=litho(uv);
    vec3 upper=texture(highMap,uv).rgb;
    if(n.z<.5) {
        float edge=clamp(1.+position.z/140.,0.,1.);
        vec3 side=vec3(.022,.052,.092)*(.32+edge+1.4*streak);
        float spec=soft(uv.x+.75*uv.y-.63-.42*cos(clock*.36),.05);
        side+=vec3(.19,.29,.38)*spec*edge;
        side+=vec3(.42,.64,.85)*soft(position.z+5.,6.);
        side+=vec3(.35,.19,.062)*soft(position.z+15.,5.);
        side+=vec3(.18,.30,.48)*soft(position.z+96.,35.);
        return side;
    }
    vec3 base=vec3(.023,.048,.091);
    vec3 layer=base+.84*pow(max(top,vec3(.0)),vec3(.77))*vec3(.93,.91,1.);
    layer+=.36*upper*vec3(.96,.80,.80);
    layer+=vec3(.049,.073,.109)*(key+.5*streak);
    if(type==0) {
        float edge=1.-smoothstep(1.,4.+aa,d);
        layer+=edge*vec3(.57,.72,.83);
        vec2 q=abs(position.xy-core.xy-core.zw*.5)-core.zw*.5;
        float rim=abs(max(q.x,q.y));
        layer+=(ice*.77+gold*.19)*exp(-rim/(1.+.45*aa));
        return layer;
    }
    float edge=1.-smoothstep(.4,1.+aa*.58,d);
    float activity=0.;
    vec3 tint=vec3(.15,.42,.54);
    if(type==1) {
        tint=vec3(.12,.45,.67);
        if(abs(index-marks.x)<.3) activity=1.;
        if(abs(index-marks.y)<.3) activity=.86;
        if(abs(index-marks.z)<.3) activity=1.;
    }
    if(type==2) { tint=vec3(.26,.47,.72); activity=marks.w; }
    if(type==3) tint=vec3(.18,.38,.52);
    if(type==4) { tint=vec3(.12,.75,.84); activity=clockState.x; }
    if(type==5) {
        tint=vec3(.36,.65,.99);
        activity=index<.5?pages.x:pages.y;
    }
    if(type==6) {
        tint=vec3(.84,.43,.78);
        activity=index<.5?pages.z:pages.w;
    }
    if(type==7) { tint=vec3(.24,.68,.92); activity=clockState.w; }
    vec3 surface=layer;
    if(type!=7) {
        // Memory macros have abstract boundaries, with the real upper routing above.
        surface=base+tint*(.24+.09*key+.11*streak)+top*.54+upper*.36;
        surface+=tint*.11*soft(d,150.);
    }
    vec3 lit=mix(tint,gold,activity);
    float border=exp(-d/(3.+aa));
    surface=mix(surface,lit,.10*activity+.24*activity*border);
    surface+=lit*(edge*(.54+.43*activity)+border*(.22+.35*activity));
    return surface;
}

void main() {
    vec3 v=normalize(eye-position);
    vec3 delta=min(local,1.-local)*dim;
    vec3 col;
    if(view==0) col=systemView(v,delta);
    else if(info.x<0.) col=vec3(.018,.029,.062);
    else col=conductor(v,delta);
    pixel=vec4(clamp(col,0.,1.),1.);
}
