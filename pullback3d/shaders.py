"""GLSL for the terrain + sky passes."""

TERRAIN_VS = """
#version 330
in vec2 in_xy;
in float in_h;
in vec2 in_g;
uniform mat4 u_vp;      // projection * rotation (camera at the origin → no float32 jitter)
uniform vec3 u_cam;
uniform float u_exag;
uniform float u_R;
out vec2 v_xy;
out vec3 v_rel;
out vec3 v_n;
void main() {
    float drop = dot(in_xy, in_xy) / (2.0 * u_R);          // spherical Earth
    vec3 p = vec3(in_xy, in_h * u_exag - drop);
    v_rel = p - u_cam;
    v_xy = in_xy;
    vec3 n = normalize(vec3(-in_g.x * u_exag, -in_g.y * u_exag, 1.0));
    vec3 up = normalize(vec3(-in_xy / u_R, 1.0));
    v_n = normalize(n + (up - vec3(0.0, 0.0, 1.0)) * n.z);
    gl_Position = u_vp * vec4(v_rel, 1.0);
}
"""

COMMON_FS = """
uniform vec3 u_cam;
uniform float u_R;
uniform vec3 u_betaR;
uniform float u_HR;
uniform float u_betaM;
uniform float u_HM;
uniform vec3 u_hazeCol;
uniform vec2 u_res;
uniform float u_vignette;

vec3 aerial(vec3 col, vec3 rel) {
    // optical depth of an exponential atmosphere along camera→point (numerical, curved Earth)
    float L = length(rel);
    vec2 tau = vec2(0.0);
    const int N = 12;
    for (int i = 0; i < N; i++) {
        float s = (float(i) + 0.5) / float(N);
        vec3 p = u_cam + rel * s;
        float a = max(p.z + dot(p.xy, p.xy) / (2.0 * u_R), 0.0);
        tau += vec2(exp(-a / u_HR), exp(-a / u_HM));
    }
    tau *= L / float(N);
    vec3 T = exp(-(u_betaR * tau.x + vec3(u_betaM * tau.y)));
    return col * T + u_hazeCol * (1.0 - T);
}

vec3 finish(vec3 col) {
    vec2 q = gl_FragCoord.xy / u_res - 0.5;
    q.x *= u_res.x / u_res.y;
    float v = 1.0 - u_vignette * smoothstep(0.25, 0.75, length(q * vec2(1.25, 1.0)));
    col *= v;
    return clamp(col, 0.0, 1.0);
}
"""

TERRAIN_FS = """
#version 330
in vec2 v_xy;
in vec3 v_rel;
in vec3 v_n;
uniform sampler2D u_t0;
uniform sampler2D u_t1;
uniform sampler2D u_t2;
uniform sampler2D u_t3;
uniform sampler2D u_t4;
uniform vec4 u_l0;  // x0, ytop, size, blend band (uv)
uniform vec4 u_l1;
uniform vec4 u_l2;
uniform vec4 u_l3;
uniform vec4 u_l4;
uniform vec3 u_sun;
uniform float u_shade;
uniform float u_dim;
uniform float u_sat;
uniform float u_detail;
out vec4 f_color;
""" + COMMON_FS + """
uint hash_u(uvec2 v) {
    v = v * 1664525u + 1013904223u;
    v.x += v.y * 1664525u; v.y += v.x * 1664525u;
    v = v ^ (v >> 16u);
    v.x += v.y * 1664525u; v.y += v.x * 1664525u;
    v = v ^ (v >> 16u);
    return v.x ^ v.y;
}
vec2 hash2(ivec2 c) {
    uint h = hash_u(uvec2(c + ivec2(400000)));
    return vec2(float(h & 0xffffu), float(h >> 16u)) / 65535.0;
}
float cells(vec2 p) {          // distance to nearest jittered point (tree crowns)
    ivec2 c = ivec2(floor(p));
    vec2 f = fract(p);
    float d = 9.0;
    for (int j = -1; j <= 1; j++)
        for (int i = -1; i <= 1; i++) {
            ivec2 o = ivec2(i, j);
            vec2 r = vec2(o) + hash2(c + o) - f;
            d = min(d, dot(r, r));
        }
    return sqrt(d);
}
vec2 luv(vec4 L) { return vec2((v_xy.x - L.x) / L.z, (L.y - v_xy.y) / L.z); }
float lw(vec2 uv, float band) {
    float e = min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y));
    return smoothstep(0.0, band, e);
}
vec4 lvl(sampler2D t, vec4 L, vec2 dx, vec2 dy) {
    return textureGrad(t, luv(L), vec2(dx.x, -dx.y) / L.z, vec2(dy.x, -dy.y) / L.z);
}
void main() {
    vec2 dx = dFdx(v_xy);
    vec2 dy = dFdy(v_xy);
    vec4 c = lvl(u_t4, u_l4, dx, dy);
    float w;
    w = lw(luv(u_l3), u_l3.w); if (w > 0.0) c = mix(c, lvl(u_t3, u_l3, dx, dy), w);
    w = lw(luv(u_l2), u_l2.w); if (w > 0.0) c = mix(c, lvl(u_t2, u_l2, dx, dy), w);
    w = lw(luv(u_l1), u_l1.w); if (w > 0.0) c = mix(c, lvl(u_t1, u_l1, dx, dy), w);
    w = lw(luv(u_l0), u_l0.w); if (w > 0.0) c = mix(c, lvl(u_t0, u_l0, dx, dy), w);
    vec3 col = c.rgb;
    if (u_detail > 0.0) {
        float fp = max(length(dx), length(dy));                  // metres per pixel
        float veg = smoothstep(0.015, 0.08, col.g - max(col.r, col.b));
        float k = u_detail * (0.35 + 0.65 * veg);
        float a1 = k * (1.0 - smoothstep(2.5, 6.5, fp));
        float a2 = k * (1.0 - smoothstep(1.0, 2.6, fp));
        if (a1 > 0.001) {
            float m1 = 1.0 - smoothstep(0.15, 0.85, cells(v_xy / 8.5));
            col *= mix(1.0, 0.80 + 0.36 * m1, a1);
            if (a2 > 0.001) {
                float m2 = 1.0 - smoothstep(0.1, 0.85, cells(v_xy / 3.4 + 17.0));
                col *= mix(1.0, 0.88 + 0.22 * m2, a2);
            }
        }
    }
    // relief shading from the DEM normal (normalised so flat ground keeps the photo's brightness)
    vec3 n = normalize(v_n);
    float lam = max(dot(n, u_sun), 0.0) / max(u_sun.z, 0.05);
    float sh = clamp(0.42 + 0.58 * lam, 0.35, 1.55);
    col *= mix(1.0, sh, u_shade);
    float g = dot(col, vec3(0.299, 0.587, 0.114));
    col = mix(vec3(g), col, u_sat);
    // spotlight: neighbouring countries fade back, Vietnam + sea stay bright
    vec3 dimmed = mix(vec3(g), col, 0.30) * 0.50 + vec3(0.0, 0.01, 0.03);
    col = mix(col, dimmed, u_dim * (1.0 - c.a));
    col = aerial(col, v_rel);
    f_color = vec4(finish(col), 1.0);
}
"""

SKY_VS = """
#version 330
in vec2 in_pos;
out vec2 v_ndc;
void main() { v_ndc = in_pos; gl_Position = vec4(in_pos, 0.0, 1.0); }
"""

SKY_FS = """
#version 330
in vec2 v_ndc;
uniform mat4 u_inv_vp;
uniform float u_cam_alt;
uniform vec3 u_zenith;
out vec4 f_color;
""" + COMMON_FS + """
void main() {
    vec4 p = u_inv_vp * vec4(v_ndc, 1.0, 1.0);
    vec3 d = normalize(p.xyz / p.w);
    vec3 up = normalize(vec3(-u_cam.xy / u_R, 1.0));
    float e = asin(clamp(dot(d, up), -1.0, 1.0));
    float dip = -acos(clamp(u_R / (u_R + max(u_cam_alt, 1.0)), 0.0, 1.0));
    float t = clamp((e - dip) / radians(55.0), 0.0, 1.0);
    vec3 col = mix(u_hazeCol, u_zenith, pow(t, 0.55));
    // thin bright band right at the horizon
    col += vec3(0.05, 0.05, 0.04) * exp(-abs(e - dip) / radians(1.2));
    f_color = vec4(finish(col), 1.0);
}
"""
