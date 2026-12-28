#version 330
in vec3 corner;
in vec3 side;
in vec3 origin;
in vec3 extent;
in vec2 identity;
uniform mat4 vp;
out vec3 position;
out vec3 n;
out vec3 local;
flat out vec3 dim;
flat out vec2 info;
void main() {
    position=origin+corner*extent;
    n=side;
    local=corner;
    dim=extent;
    info=identity;
    gl_Position=vp*vec4(position,1.);
}
