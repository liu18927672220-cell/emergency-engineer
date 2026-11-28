"""
شيدرات الإضاءة (GLSL 1.40) مكتوبة بالكود وخفيفة على كروت اللابتوبات:

soft_shader:  إضاءة لكل بكسل (مو لكل وجه) فيها:
   - ضوء رئيسي من السقف + إضاءة محيطة من نوعين (فوق فاتح / تحت أغمق) مثل الغرف الحقيقية
   - لمعة خفيفة (Specular) تخلي البلاستك والمعدن يبينون واقعيين
   - الأشياء القريبة من الأرض أغمق شوية (تظليل محيطي تقريبي)
char_shader:  نفس الإضاءة للشخصيات + قص الشعر الشفاف (alpha test) + حركة صدر المريض وهو يتنفس
   (الحركة تنحسب بكارت الشاشة: نزيح نقاط منطقة الصدر باتجاه الـ normal).
"""
from ursina.shader import Shader

_LIGHT = """
uniform vec3 cam_pos;
uniform float quality;          // 1 = جودة عالية (لمعة)، 0 = أخف لكروت الشاشة الضعيفة
vec3 shade(vec3 base, vec3 n, vec3 wpos, float spec_k) {
    vec3 L = normalize(vec3(0.3, 1.0, -0.35));
    float ndl = dot(n, L);
    vec3 sky = vec3(1.0, 1.0, 0.98);
    vec3 ground = vec3(0.55, 0.57, 0.6);
    vec3 amb = mix(ground, sky, 0.5 + 0.5 * n.y) * 0.62;
    vec3 col = base * (amb + vec3(0.42) * max(ndl, 0.0) + vec3(0.06) * max(-n.x, 0.0));
    // تظليل قرب الأرض والزوايا
    float ao = mix(0.78, 1.0, clamp(wpos.y / 0.6, 0.0, 1.0));
    col *= ao;
    if (quality < 0.5) return col;
    // لمعة Blinn-Phong
    vec3 V = normalize(cam_pos - wpos);
    vec3 Hh = normalize(L + V);
    float sp = pow(max(dot(n, Hh), 0.0), 40.0) * spec_k;
    // لمعة ثانية من ضوء السقف فوق الكاميرا (تبيّن حواف الأجهزة)
    vec3 L2 = normalize(vec3(0.0, 1.0, 0.0) + V * 0.6);
    sp += pow(max(dot(n, normalize(L2 + V)), 0.0), 60.0) * spec_k * 0.6;
    return col + vec3(sp);
}
"""

soft_shader = Shader(name="soft_shader", language=Shader.GLSL, vertex="""
#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
in vec3 p3d_Normal;
in vec4 p3d_Color;
out vec2 texcoord;
out vec3 world_normal;
out vec3 world_pos;
out vec4 vertex_color;
void main() {
    vertex_color = p3d_Color;
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    texcoord = p3d_MultiTexCoord0;
    world_normal = mat3(p3d_ModelMatrix) * p3d_Normal;
    world_pos = (p3d_ModelMatrix * p3d_Vertex).xyz;
}
""", fragment="""
#version 140
uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;
in vec2 texcoord;
in vec3 world_normal;
in vec3 world_pos;
in vec4 vertex_color;
out vec4 fragColor;
""" + _LIGHT + """
void main() {
    vec4 c = texture(p3d_Texture0, texcoord) * p3d_ColorScale * vertex_color;
    vec3 rgb;
    if (length(world_normal) > 0.01) {          // بعض النماذج ما بيها normals
        rgb = shade(c.rgb, normalize(world_normal), world_pos, 0.16);
    } else {
        rgb = c.rgb * 0.9;
    }
    fragColor = vec4(rgb, c.a);
}
""", geometry="")


char_shader = Shader(name="char_shader", language=Shader.GLSL, vertex="""
#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
uniform float breath;
uniform vec3 chest;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
in vec3 p3d_Normal;
out vec2 texcoord;
out vec3 world_normal;
out vec3 world_pos;
void main() {
    vec4 v = p3d_Vertex;
    // التنفس: الصدر والبطن يرتفعون للأمام (−Y بإحداثيات النموذج)
    vec3 d = (v.xyz - chest) / vec3(0.17, 0.14, 0.2);
    float w = exp(-dot(d, d)) * clamp(-p3d_Normal.y, 0.0, 1.0);
    v.xyz += p3d_Normal * breath * w;
    gl_Position = p3d_ModelViewProjectionMatrix * v;
    texcoord = p3d_MultiTexCoord0;
    world_normal = mat3(p3d_ModelMatrix) * p3d_Normal;
    world_pos = (p3d_ModelMatrix * v).xyz;
}
""", fragment="""
#version 140
uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;
in vec2 texcoord;
in vec3 world_normal;
in vec3 world_pos;
out vec4 fragColor;
""" + _LIGHT + """
void main() {
    vec4 c = texture(p3d_Texture0, texcoord) * p3d_ColorScale;
    if (c.a < 0.45) discard;                   // الشعر والرموش
    vec3 n = normalize(world_normal);
    if (!gl_FrontFacing) n = -n;
    fragColor = vec4(shade(c.rgb * 1.08, n, world_pos, 0.05), 1.0);
}
""", geometry="", default_input={"breath": 0.0, "chest": (0.0, -0.1, 1.25)})
