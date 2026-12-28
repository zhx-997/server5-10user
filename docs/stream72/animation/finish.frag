#version 330
uniform sampler2D original;
uniform int closeup;
uniform vec2 focus;
in vec2 uv;
out vec4 pixel;

void main(){
    vec3 base=textureLod(original,uv,0.).rgb;
    vec3 halfBlur=textureLod(original,uv,1.5).rgb;
    vec3 blur=textureLod(original,uv,3.6).rgb;
    vec3 halo=textureLod(original,uv,5.6).rgb;
    float y=uv.y-focus.y;
    if(closeup>0) {
        float softness=smoothstep(.16,.62,abs(y+.05*(uv.x-focus.x)));
        base=mix(base,halfBlur,.72*softness);
        base=mix(base,blur,.27*softness*softness);
        vec3 glow=max(blur-.28,vec3(0.));
        base+=glow*.23+halo*.065;
        base+=vec3(.94,.44,.06)*max(0.,halo.r-halo.b)*.62;
    } else {
        base+=.07*halo+.09*max(vec3(0.),blur-.45);
        base=mix(base,halfBlur,.08);
    }
    vec2 d=uv-vec2(.62,.54);
    vec3 air=vec3(.019,.041,.069)*exp(-6.*dot(d,d));
    vec3 color=base+air;
    color*=1.05-.52*dot(d,d);
    float shade=smoothstep(.11,.52,uv.x);
    color=mix(vec3(.018,.034,.061),color,.065+.935*shade);
    color=mix(vec3(.012,.026,.048),color,.09+.91*smoothstep(.075,.23,uv.y));
    color*=.21+.79*smoothstep(.045,.19,1.-uv.y);
    pixel=vec4(color,1.);
}
