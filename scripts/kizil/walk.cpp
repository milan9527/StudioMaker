// Offline perspective renderer. Units are metres, +Z points into the chamber.
#include <bits/stdc++.h>
using namespace std;
#ifdef PANORAMA
constexpr int W = 1024, H = W, N = W * H;
#else
constexpr int W = 1280, H = 720, N = W * H;
#endif
constexpr float PI = 3.14159265f;
float sq(float x) { return x * x; }
float sat(float x) { return clamp(x, 0.f, 1.f); }
float ease(float x) {
  x = sat(x);
  return x * x * (3 - 2 * x);
}
struct V {
  float x, y, z;
  V operator+(V a) const { return {x + a.x, y + a.y, z + a.z}; }
  V operator-(V a) const { return {x - a.x, y - a.y, z - a.z}; }
  V operator*(float l) const { return {x * l, y * l, z * l}; }
  float len2() const { return x * x + y * y + z * z; }
  V unit() const { return *this * (1 / sqrt(len2() + 1e-15f)); }
  V cross(V a) const {
    return {y * a.z - z * a.y, z * a.x - x * a.z, x * a.y - y * a.x};
  }
};
using U = unsigned int;
using B = unsigned char;
struct Tex {
  vector<U> p[11];
  void load(int id) {
    if (p[0].size())
      return;
    ifstream f("textures/" + to_string(id), ios::binary);
    vector<B> b(1024 * 1024 * 3);
    if (!f.read((char *)b.data(), b.size()))
      abort();
    for (int i = 0; i < 1024 * 1024 * 3; i += 3)
      p[0].push_back(b[i] | b[i + 1] << 8 | b[i + 2] << 16);
    for (int l = 1, w = 512; l <= 10; l++, w /= 2) {
      auto &a = p[l - 1];
      for (int y = 0; y < w; y++)
        for (int x = 0; x < w; x++) {
          int k = 4 * w * y + x * 2;
          auto avg = [](U a, U b) {
            return (a & b) + (((a ^ b) & 0xfefefe) >> 1);
          };
          p[l].push_back(
              avg(avg(a[k], a[k + 1]), avg(a[k + 2 * w], a[k + 2 * w + 1])));
        }
    }
  }
} tex[500];
struct P {
  V p;
  float u, v;
  V c;
};
struct Tri {
  int a, b, c, mat;
};
vector<P> mesh, view;
vector<Tri> triangles;
vector<V> lamps;
float depth[N], vignette[N];
U pixels[N];
V tint(int hex) {
  return {(hex >> 16) / 255.f, ((hex >> 8) & 255) / 255.f, (hex & 255) / 255.f};
}
int idx, kind, roof, A, Bm, C, E;
float R, D, h, wall, lw, lh, rw, rh, base, door, eye, entry;
bool sacred;
float aim;
mt19937 rng;
float rnd() { return rng() / float(rng.max()); }
template <class F>
void grid(int m, int n, int mat, F fun, float us = 1, float vs = 1,
          int color = 0xffffff, float power = 1) {
  if (mat >= 0)
    tex[mat].load(mat);
  int start = mesh.size();
  for (int j = 0; j <= n; j++)
    for (int i = 0; i <= m; i++) {
      float u = float(i) / m, v = float(j) / n;
      V p = fun(u, v);
      mesh.push_back({p, u * us, v * vs, tint(color) * power});
      int t = start + j * (m + 1) + i;
      if (i && j) {
        triangles.push_back({t - m - 2, t - m - 1, t, mat});
        triangles.push_back({t - m - 2, t, t - 1, mat});
      }
    }
}
void plane(V p, V a, V b, int mat, float u = 1, float v = 1, int col = 0xffffff,
           float power = 1) {
  int m = clamp(int(7 * sqrt(a.len2())), 1, 32),
      n = clamp(int(7 * sqrt(b.len2())), 1, 32);
  grid(
      m, n, mat, [&](float x, float y) { return p + a * x + b * y; }, u, v, col,
      power);
}
void box(float x, float y, float z, float w, float ht, float d, int mat,
         int col = 0xffffff, float f = 1) {
  V p{x - w / 2, y + ht, z - d / 2}, a{w, 0, 0}, b{0, -ht, 0}, c{0, 0, d};
  plane(p, a, b, mat, 1, 1, col, f);
  plane(p, a, c, mat, 1, 1, col, 1.12 * f);
  plane(p, c, b, mat, 1, 1, col, .78 * f);
  plane(p + a, c, b, mat, 1, 1, col, .88 * f);
  plane(p + b, a, c, mat, 1, 1, col, .6 * f);
  plane(p + c, a, b, mat, 1, 1, col, f);
}
void ell(V p, float a, float b, float c, int color, float roll = 0, float f = 1,
         int m = 20, int n = 12) {
  grid(
      m, n, -1,
      [&](float u, float v) {
        float t = PI * (v - .5f), x = a * cos(t) * sin(u * 2 * PI),
              y = b * sin(t);
        return p + V{x * cos(roll) - y * sin(roll),
                     x * sin(roll) + y * cos(roll),
                     -c * cos(t) * cos(u * 2 * PI)};
      },
      1, 1, color, f);
}
void tube(V a, V b, float r, float s, int color, float f = 1, int m = 12) {
  V t = (b - a).unit(),
    l = t.cross(abs(t.y) > .9f ? V{1, 0, 0} : V{0, 1, 0}).unit(),
    k = t.cross(l);
  grid(
      m, 2, -1,
      [&](float u, float v) {
        return a + (b - a) * v +
               (l * cos(u * 2 * PI) + k * sin(u * 2 * PI)) * (r + (s - r) * v);
      },
      1, 1, color, f);
}
void pot(V p, float scale, int col) {
  float r[] = {.17, .2, .32, .36, .34, .28, .18, .17, .21, .21, .15, .13};
  float y[] = {0, .04, .23, .45, .55, .63, .69, .75, .78, .81, .81, .64};
  grid(
      24, 11, -1,
      [&](float u, float v) {
        int j = round(v * 11);
        return p +
               V{sin(u * 2 * PI) * r[j], y[j], -cos(u * 2 * PI) * r[j]} * scale;
      },
      1, 1, col);
  ell(p + V{0, .69f * scale, 0}, .15f * scale, .02f * scale, .15f * scale,
      0x371617);
  for (int k : {2, 4, 7})
    ell(p + V{0, y[k] * scale, 0}, (r[k] + .008f) * scale, .017f * scale,
        (r[k] + .008f) * scale, 0x693527);
}
const int gold = 0xffbf54;
void lamp(V p, float s) {
  int brass = 0xbd7630;
  tube(p, p + V{0, s * .13f, 0}, s * .25f, s * .085f, brass);
  tube(p + V{0, s * .13f, 0}, p + V{0, s * .75f, 0}, s * .055f, s * .037f,
       gold);
  for (float v : {.24f, .56f, .72f})
    ell(p + V{0, s * v, 0}, s * .09f, s * .04f, s * .09f, brass);
  tube(p + V{0, s * .72f, 0}, p + V{0, s * .95f, 0}, s * .047f, s * .28f,
       brass);
  ell(p + V{0, s * .95f, 0}, s * .28f, s * .035f, s * .28f, gold);
  V q = p + V{0, s * 1.075f, 0};
  ell(q, .04f * s, .112f * s, .04f * s, 0xffe187, .12f, 4);
  lamps.push_back(q);
}
void shade() {
  view.resize(mesh.size());
  vector<V> normal(mesh.size());
  for (auto t : triangles)
    if (t.mat < 0) {
      V a = mesh[t.a].p, b = mesh[t.b].p, c = mesh[t.c].p;
      V v = (b - a).cross(c - a).unit();
      for (int i : {t.a, t.b, t.c})
        normal[i] = normal[i] + v;
    }
  int i = 0;
  for (auto &p : mesh) {
    V q = p.p;
    V n = normal[i++].unit();
    if (n.z > 0)
      n = n * (-1);
    float x = abs(q.x), z = q.z / D, y = q.y / h;
    float edge = 1 - .34f * exp(-13 * abs(x / R - 1)) -
                 .27f * exp(-16 * abs(z - 1)) - .24f * exp(-17 * abs(y));
    float light = (.41f + .32f * exp(-sq(x / R) * 1.8f) +
                   .26f * exp(-sq((y - .54f) * 2))) *
                  edge;
    light += .48f * exp(-sq(z * 2.65f) - sq(q.x / (door + .2f)) -
                        sq((q.y - eye) / 1.35f));
    if (q.z < 0)
      light += .39f;
    if (q.z > D + .02f)
      light *= .24f;
    if (q.y < .004f && q.z > 0) {
      light *= .78f + .42f * exp(-sq((q.x - z * .33f) / door) - sq(z * 1.7f));
      light *= 1 - .48f * exp(-sq((z - .88f) * 5) - sq(x / R * 1.6f));
    }
    if (n.len2() > .1f)
      light *= max(.33f, .61f + .32f * n.y - .33f * n.x - .30f * n.z);
    if (n.len2() > .1f) {
      light *= .94f + .038f * sin(475 * q.x + sin(351 * q.y) * 2) +
               .022f * cos(539 * q.z);
      if (q.y > aim && sacred)
        light *= .945f;
    }
    float glow = 0;
    for (auto l : lamps)
      glow += .68f / (1 + 11 * (l - q).len2());
    p.c = {p.c.x * (light + glow), p.c.y * (light * .95f + glow * .56f),
           p.c.z * (light * .86f + glow * .19f)};
  }
}
P mixp(P a, P b, float t) {
  return {a.p + (b.p - a.p) * t, a.u + (b.u - a.u) * t, a.v + (b.v - a.v) * t,
          a.c + (b.c - a.c) * t};
}
float focal;
P project(P a) {
  float k = 1 / a.p.z;
  a.p = {W * .5f + a.p.x * k * focal, H * .5f - a.p.y * k * focal, k};
  a.u *= k;
  a.v *= k;
  a.c = a.c * k;
  return a;
}
inline int chan(float x) { return clamp(int(x), 0, 255); }
void tri(P a, P b, P c, int mat) {
  if (a.p.y > b.p.y)
    swap(a, b);
  if (b.p.y > c.p.y)
    swap(b, c);
  if (a.p.y > b.p.y)
    swap(a, b);
  int top = max(0, int(ceil(a.p.y))), end = min(H, int(ceil(c.p.y)));
  if (top >= end || max({a.p.x, b.p.x, c.p.x}) < 0 ||
      min({a.p.x, b.p.x, c.p.x}) >= W)
    return;
  float dy = 1 / (c.p.y - a.p.y);
  for (int y = top; y < end; y++) {
    P l = mixp(a, c, (y - a.p.y) * dy),
      r = y < b.p.y ? mixp(a, b, (y - a.p.y) / (b.p.y - a.p.y))
                    : mixp(b, c, (y - b.p.y) / (c.p.y - b.p.y));
    if (l.p.x > r.p.x)
      swap(l, r);
    int x = max(0, int(ceil(l.p.x))), e = min(W, int(ceil(r.p.x)));
    if (x >= e)
      continue;
    float inv = 1 / (r.p.x - l.p.x), dz = (r.p.z - l.p.z) * inv,
          du = (r.u - l.u) * inv, dv = (r.v - l.v) * inv;
    V dc = (r.c - l.c) * inv;
    P o = mixp(l, r, (x - l.p.x) * inv);
    const U *buf = nullptr;
    int mask = 0, sh = 0, w = 0;
    if (mat >= 0) {
      float delta =
          max(abs(l.u / l.p.z - r.u / r.p.z), abs(l.v / l.p.z - r.v / r.p.z)) *
          inv;
      int mip = clamp(ilogbf(max(1.f, delta * 1120)), 0, 9);
      sh = 10 - mip;
      w = 1 << sh;
      mask = w - 1;
      buf = tex[mat].p[mip].data();
    }
    for (int j = y * W + x, last = y * W + e; j < last;
         j++, o.p.z += dz, o.u += du, o.v += dv, o.c = o.c + dc) {
      if (depth[j] >= o.p.z)
        continue;
      depth[j] = o.p.z;
      float k = 1 / o.p.z;
      U t = 0xffffff;
      if (buf) {
        float u = o.u * k * w, v = o.v * k * w;
        int X = int(u) & mask, Y = (int(v) & mask) << sh;
        int J = (X + 1) & mask, K = ((int(v) + 1) & mask) << sh;
        U f = int((u - int(u)) * 256), g = int((v - int(v)) * 256);
        auto lerp = [](U x, U y, U a) {
          U b = 256 - a;
          return ((((x & 0xff00ff) * b + (y & 0xff00ff) * a) >> 8) & 0xff00ff) |
                 ((((x & 0xff00) * b + (y & 0xff00) * a) >> 8) & 0xff00);
        };
        t = lerp(lerp(buf[Y + X], buf[Y + J], f),
                 lerp(buf[K + X], buf[K + J], f), g);
      }
      V color = o.c * (k * vignette[j]);
      pixels[j] = chan((t & 255) * color.x) |
                  (chan(((t >> 8) & 255) * color.y) << 8) |
                  (chan((t >> 16) * color.z) << 16);
    }
  }
}
void render(V eyePos, float yaw, float pitch, float fade, float time) {
  fill_n(depth, N, 0);
#ifdef PANORAMA
  fill_n(pixels, N, 0xf7e7ca);
#else
  fill_n(pixels, N, 0x130f13);
#endif
  float sy = sin(yaw), cy = cos(yaw), sp = sin(pitch), cp = cos(pitch);
  auto camera = [&](V q) {
    V v = q - eyePos;
    float z = v.z * cy + v.x * sy;
    return V{v.x * cy - v.z * sy, v.y * cp - z * sp, v.y * sp + z * cp};
  };
  constexpr float near = .033f;
  for (int i = 0; i < (int)mesh.size(); i++) {
    P p = mesh[i];
    p.p = camera(p.p);
    p.c = p.c * fade;
    view[i] = p.p.z >= near ? project(p) : p;
    if (p.p.z < near)
      view[i].p.z = -1;
  }
  for (auto t : triangles) {
    auto &a = view[t.a], &b = view[t.b], &c = view[t.c];
    if (min(a.p.z, min(b.p.z, c.p.z)) > 0) {
      tri(a, b, c, t.mat);
      continue;
    }
    if (max(a.p.z, max(b.p.z, c.p.z)) < 0)
      continue;
    P poly[5];
    int count = 0;
    P prev = mesh[t.c];
    prev.p = camera(prev.p);
    prev.c = prev.c * fade;
    for (auto k : {t.a, t.b, t.c}) {
      P p = mesh[k];
      p.p = camera(p.p);
      p.c = p.c * fade;
      if ((p.p.z >= near) != (prev.p.z >= near))
        poly[count++] =
            project(mixp(prev, p, (near - prev.p.z) / (p.p.z - prev.p.z)));
      if (p.p.z >= near)
        poly[count++] = view[k];
      prev = p;
    }
    for (int k = 2; k < count; k++)
      tri(poly[0], poly[k - 1], poly[k], t.mat);
  }
  int j = 0;
  for (auto lamp : lamps) {
    V v = camera(lamp);
    if (v.z < .15f)
      continue;
    int X = W / 2 + v.x * focal / v.z, Y = H / 2 - v.y * focal / v.z;
    if (X >= 0 && X < W && Y >= 0 && Y < H &&
        depth[Y * W + X] > 1 / (v.z - .11f))
      continue;
    int r = clamp(int(145 / v.z), 16, 190);
    float f =
        fade * (.9f + .055f * sin(time * 11 + j++) + .04f * sin(time * 17));
    for (int y = max(0, Y - r); y < min(H, Y + r); y++)
      for (int x = max(0, X - r); x < min(W, X + r); x++) {
        float a = (sq(y - Y) + sq(x - X)) / sq(r);
        if (a >= 1)
          continue;
        float g = f * sq(1 - a) / (1 + 57 * a);
        U &t = pixels[y * W + x];
        t = chan((t & 255) + 236 * g) |
            (chan(((t >> 8) & 255) + 121 * g) << 8) |
            (chan((t >> 16) + 35 * g) << 16);
      }
  }
  fwrite(pixels, sizeof(pixels), 1, stdout);
}
void buddha(V origin, float s, bool standing) {
  // Local coordinates run from lotus seat to ushnisha.
  auto pt = [&](float x, float y, float z) { return origin + V{x, y, z} * s; };
  int flesh = idx % 4 == 0 ? 0xefbe83 : idx % 4 == 3 ? 0xffcf85 : 0xebb36d;
  int robe = (int[]){0xb04020, 0xd97923, 0xa83818, 0xcd5b24, 0xe79b3d}[idx % 5];
  if (idx % 9 == 0)
    robe = 0x41716d;
  int hair = 0x242032, ink = 0x4b2118;
  auto oval = [&](float x, float y, float z, float a, float b, float c, int co,
                  float tilt = 0, float f = 1, int n = 18) {
    ell(pt(x, y, z), s * a, s * b, s * c, co, tilt, f, n, max(6, n / 2));
  };
  auto ln = [&](V a, V b, float r, float t, int c) {
    tube(origin + a * s, origin + b * s, s * r, s * t, c);
  };
  float offset = standing ? .68f : 0;
  // A painted aureole behind the head
  grid(
      96, 8, 6,
      [&](float a, float b) {
        return pt(.356f * b * sin(a * PI * 2),
                  .835f + .356f * b * cos(a * PI * 2), .175f);
      },
      1, 1, 0xffffff, 1.36);
  for (int i = mesh.size() - 97 * 9; i < (int)mesh.size(); i++) {
    auto &p = mesh[i];
    p.u = .5f + (p.p.x - origin.x) / (.712f * s);
    p.v = .5f - ((p.p.y - origin.y) / s - .835f) / .712f;
  }
  if (standing) {
    grid(
        64, 38, -1,
        [&](float u, float v) {
          float a = 2 * PI * u, r = .192f - .042f * v +
                                    .009f * cos(18 * a + v * 2) +
                                    .008f * sin(42 * v);
          return pt(r * sin(a), -.605f + .99f * v - .018f * cos(3 * a),
                    -r * .66f * cos(a));
        },
        1, 1, robe);
    for (int k : {-1, 1})
      oval(k * .085f, -.628f, -.053f, .069f, .05f, .143f, flesh);
  } else {
    oval(0, .112f, .002f, .399f, .112f, .187f, robe, 0, 1, 44);
    for (int k : {-1, 1}) {
      oval(k * .188f, .12f, -.082f, .226f, .099f, .126f, robe, k * .072f, 1,
           34);
      oval(k * .083f, .176f, -.142f, .163f, .04f, .078f, flesh, k * .18f);
      for (int i = 0; i < 6; i++) {
        float t = i * .014f;
        oval(k * (.237f - t), .087f + t, -.118f, .149f - t * .4f, .018f, .099f,
             robe, .06f * k, 1.22f);
      }
    }
  }
  // Pleated shoulder mantle
  grid(
      72, 72, -1,
      [&](float u, float v) {
        float a = 2 * PI * u, x = sin(a), y = .105f + .57f * v;
        float r = .178f + .043f * pow(sin(PI * v), 3) - .07f * pow(v, 9);
        float fold = sin(73 * v - 10 * x * x + 9 * x + 4 * sin(v * 7));
        float d =
            .14f + .021f * sin(PI * v) - .055f * pow(v, 10) + .009f * fold;
        return pt(x * r, y, -cos(a) * d);
      },
      1, 1, robe);
  for (int j = 0; j < 3; j++) {
    grid(
        48, 4, -1,
        [&](float u, float v) {
          float x = u * 2 - 1;
          return pt(x * .181f,
                    .50f + .092f * x * x + .038f * x + .01f * v + j * .019f,
                    -.169f * sqrt(1 - .71f * x * x) - .005f * sin(v * PI));
        },
        1, 1, j == 2 ? gold : robe, 1.09f);
  }
  for (int k : {-1, 1}) {
    bool up = k < 0 && idx % 3 != 1;
    V a{.164f * k, .578f, 0}, b{.234f * k, .325f, -.07f},
        c{up         ? -.177f
          : standing ? .214f
                     : .045f,
          up         ? .484f
          : standing ? .06f
                     : .247f,
          up ? -.217f : -.203f};
    oval(a.x, a.y, a.z, .094f, .095f, .118f, robe);
    ln(a, b, .095f, .061f, robe);
    oval(b.x, b.y, b.z, .062f, .065f, .062f, robe);
    ln(b, c, .061f, .036f, up ? flesh : robe);
    for (int j = 0; j < 6; j++) {
      float f = .13f * j;
      ln(a + (b - a) * f, a + (b - a) * (f + .08f), .1f - .034f * f,
         .097f - .034f * f, robe);
    }
    if (up) {
      oval(c.x, .531f, c.z, .045f, .06f, .024f, flesh);
      for (int j = -2; j < 2; j++)
        oval(c.x + .018f * (j + .5f), .59f - .008f * abs(j), c.z, .010f, .047f,
             .012f, flesh, .05f * j);
      oval(c.x + .043f, .541f, c.z, .013f, .033f, .017f, flesh, -.61f);
    } else {
      oval(c.x, c.y, c.z, .073f, .028f, .044f, flesh);
      for (int j = 0; j < 4; j++)
        oval(c.x - k * .061f, c.y + .01f * j - .012f, c.z - .013f * j, .046f,
             .008f, .012f, flesh);
    }
  }
  ln({0, .61f, 0}, {0, .772f, 0}, .102f, .088f, flesh);
  for (int j = 0; j < 3; j++)
    oval(0, .665f + .017f * j, 0, .096f, .009f, .099f, flesh, 0, .87f);
  // Rounded jaw, cheeks and forehead
  grid(
      48, 40, -1,
      [&](float u, float v) {
        float a = PI * 2 * u, b = (v - .5f) * PI;
        float w = .14f * cos(b) * (.95f + .18f * sin(b));
        return pt(w * sin(a), .825f + .157f * sin(b),
                  -.015f - .133f * cos(b) * cos(a) + .032f * min(0.f, sin(b)));
      },
      1, 1, flesh);
  oval(0, .912f, .014f, .151f, .11f, .157f, hair, 0, 1, 34);
  oval(0, 1.012f, .021f, .074f, .071f, .074f, hair);
  for (int j = 0; j < 6; j++)
    for (int k = 0; k < 19 - j * 2; k++) {
      float a = (k + .5f * (j % 2)) / (18 - j * 2) * PI * 1.28f - PI * .64f,
            b = .29f * j;
      oval(.148f * sin(a) * cos(b), .905f + .117f * sin(b) - .017f * sq(sin(a)),
           .006f - .151f * cos(a) * cos(b), .019f, .019f, .02f, hair, 0, 1.3f,
           8);
    }
  for (int k : {-1, 1}) {
    oval(k * .143f, .797f, .0f, .025f, .075f, .032f, flesh, -.16f * k);
    oval(k * .145f, .806f, -.021f, .013f, .044f, .014f, 0xb36435, -.16f * k);
    oval(k * .134f, .733f, -.009f, .021f, .032f, .024f, flesh);
    for (int j = 0; j < 2; j++)
      grid(
          24, 3, -1,
          [&](float u, float v) {
            float x = .016f + .081f * u;
            float y = (j ? .816f : .841f) + (j ? -.008f : .013f) * sin(PI * u) +
                      .008f * v * sin(PI * u) + .005f * u;
            float f = (y - .825f) / .157f;
            return pt(k * x, y,
                      -.019f -
                          .133f * sqrt(1 - f * f -
                                       sq(x / (.14f * (.95f + .18f * f)))) +
                          .032f * min(0.f, f));
          },
          1, 1, ink);
  }
  oval(0, .802f, -.146f, .013f, .041f, .019f, flesh);
  oval(0, .773f, -.148f, .02f, .013f, .018f, flesh);
  for (int k : {-1, 1}) {
    oval(.012f * k, .744f, -.148f, .018f, .006f, .007f, 0xa73721, .105f * k);
    oval(.018f * k, .776f, -.149f, .01f, .006f, .009f, flesh);
  }
  oval(0, .741f, -.15f, .028f, .0022f, .006f, ink);
  oval(0, .736f, -.145f, .023f, .005f, .008f, 0xce6242);
  oval(0, .866f, -.148f, .006f, .006f, .006f, 0xffe18c, 0, 1.6f);
  float z = -offset;
  for (int j = 0; j < 2; j++)
    for (int k = 0; k < 22; k++) {
      float a = (k + .5f * j) * PI / 11;
      oval(.398f * sin(a), z - .061f - .058f * j, -.215f * cos(a), .065f, .062f,
           .045f, j ? 0xb34129 : gold, -sin(a) * .48f);
    }
  oval(0, z - .012f, 0, .435f, .03f, .241f, gold, 0, 1, 48);
}
void domestic() {
  int side = idx % 2 ? 1 : -1;
  float s = min({1.f, R * .83f, D * .43f, h * .46f});
  float x = side * R * .63f;
  int style = (idx * 17 + idx / 7) % 6;
  if (style % 3) {
    float w = min(.86f * R, s), l = min(1.56f * w, .59f * D);
    box(0, .001f, D * .44f, w, .009f, l, 3, style > 2 ? 0xb58151 : 0xe2b978);
    for (int b : {-1, 1})
      plane({-.5f * w, .011f, D * .44f + b * l * .39f}, {w, 0, 0},
            {0, 0, l * .071f}, style > 2 ? 9 : 5, 5, 1);
  }
  if (kind == 0) {
    if (style != 2) {
      float z = (style % 2 ? .48f : .26f) * D;
      box(-x * 1.56f, h * .52f, z, .09f * s, .05f * s, D * .31f, 1);
      for (int j = -2; j <= 2; j++)
        pot({-x * 1.52f, h * .52f + .05f * s, z + .056f * j * D},
            min(.072f * D, .24f * s) * (.74f + rnd() * .26f),
            j % 2 ? 0x96452c : 0xc58f51);
    }
    if (style == 3 || style == 1) {
      for (int b : {-1, 1})
        box(.58f * b * R, .26f * h, D - .055f * s, .21f * R, .45f * h,
            .062f * s, 3, style == 1 ? 0xae5736 : 0x806842);
    }
    box(x, 0, D * .635f, R * .65f, s * .38f, D * .68f, 2);
    box(x, .38f * s, D * .635f, R * .62f, s * .035f, D * .64f, 3);
    box(x, .414f * s, D * .855f, R * .53f, s * .06f, D * .13f, 4);
    for (int k = 0; k < 4; k++) {
      float z = D * (.49f + .043f * k);
      box(x, .414f * s, z, R * .61f, s * .022f, D * .043f, k % 2 ? 3 : 5);
    }
    box(-x * .68f, .32f * s, .74f * D, R * .75f, .071f * s, D * .21f, 1);
    for (int k : {-1, 1})
      for (int b : {-1, 1})
        box(-x * .68f + k * .32f * R, 0, .74f * D + b * .088f * D, .06f * s,
            .32f * s, .06f * s, 1);
    for (int j = 0; j < 7; j++)
      box(-x * .68f, .392f * s + j * .016f * s, .74f * D, .38f * s, .014f * s,
          .17f * s, j % 2 ? 3 : 4);
    lamp({-x * .68f + .26f * R, .391f * s, .75f * D}, s * .32f);
    pot({-x, 0, .48f * D}, s * .52f, 0xc27644);
    // Painted recess and a narrow projecting sill
    box(0, h * .38f, D - .055f * s, R * .67f, h * .36f, .087f * s, 1, 0x321f1d);
    box(0, h * .35f, D - .1f * s, R * .78f, h * .033f, .23f * s, 2);
    plane({-.29f * R, h * .71f, D - .101f * s}, {.58f * R, 0, 0},
          {0, -.32f * h, 0}, style % 2 ? 3 : 0, 1, 1, 0x99744f);
    pot({0, h * .386f, D - .165f * s}, s * .31f, 0xc17749);
  } else {
    int count = 2 + idx % 5;
    if (style != 1) {
      float size = min(R * .36f, D * .21f);
      for (int j = 0; j < 3; j++) {
        float w = size * (1.15f - .11f * j);
        box(0, size * .7f * j, D * .82f, 1.8f * w, size * .687f, w,
            style % 2 ? 1 : 3);
        for (int b : {-1, 1})
          box(b * .54f * w, size * .7f * j, D * .82f, .07f * w, size * .694f,
              w * 1.018f, 1, 0x69352b);
      }
    }
    for (int k : {-1, 1}) {
      for (int j = 0; j < 2; j++) {
        float y = (.04f + .72f * j) * s;
        box(x * k, y, .65f * D, .63f * R, .071f * s, .62f * D, 1);
        for (int b = 0; b < count; b++) {
          float size = min({.79f * s, D * .77f / count, .73f * R});
          pot({x * k, y + .071f * s, D * (.35f + .6f * (b + .5f) / count)},
              size * (.74f + .24f * rnd()), b % 3 ? 0xcf8548 : 0x935337);
        }
      }
      for (int a : {-1, 1})
        for (int b : {-1, 1})
          box(k * x + a * .29f * R, 0, D * (.65f + .3f * b), s * .06f, s * 1.5f,
              s * .06f, 1);
    }
    for (int j = -1; j < 2; j++)
      pot({j * .38f * s, 0, .86f * D}, s * .5f, 0xba6237);
  }
  lamp({x, .01f, D * .22f}, .62f * s);
}
void room() {
  sacred = A != 0;
  bool open = kind == 6 || D < .9f, pillar = kind == 2 || kind == 7,
       trans = roof == 2;
  float rise = min(h * .38f, (trans ? D * .5f : R) * .9f);
  if (wall > h * .38f && wall < h * .98f)
    rise = h - wall;
  if (roof == 3 || roof == 8)
    rise = 0;
  base = h - rise;
  eye = min(1.56f, min(.57f * h, .81f * base));
  door = open ? .95f * R : min(.63f, .55f * R);
  entry = open ? h : min(h * .89f, max(eye * 1.33f, min(2.23f, base)));
  float sc = min({1.f, 2 * door, h * .56f}), lip = .093f * sc;
  plane({-R - 4, 0, -3}, {2 * R + 8, 0, 0}, {0, 0, D + 5}, 2, R + 4,
        (D + 5) * .5f, 0xffe4bc);
  int trim = idx % 3 ? 5 : 9;
  for (int k : {-1, 1}) {
    box(k * (door + (R + 2 - door) * .5f), 0, -lip, R + 2 - door, h + 4,
        lip * 2, 2);
    box(k * (door + .4f * lip), 0, -lip, 1.45f * lip, entry, lip * 3, 1);
    plane({k * door - .053f * sc, entry, -lip * 2.52f}, {.106f * sc, 0, 0},
          {0, -entry, 0}, sacred ? trim : 1, 1, sacred ? 9 : 1);
  }
  box(0, entry, -lip, 2 * door, h + 4, 2 * lip, 2);
  box(0, entry, -lip, door * 2.55f, .16f * sc, lip * 3, 1);
  if (sacred)
    plane({-door * 1.22f, entry + .146f * sc, -lip * 2.51f},
          {door * 2.44f, 0, 0}, {0, -.134f * sc, 0}, trim, 5);
  auto panels = [&](V p, V a, float y, float ht, int art) {
    float len = sqrt(a.len2());
    auto band = [&](float top, float bottom, int mat, float us,
                    int co = 0xffffff) {
      plane(p + V{0, y + top * ht, 0}, a, {0, -ht * (top - bottom), 0}, mat, us,
            1, co);
    };
    if (!art) {
      band(1, .13f, 0, len / 2);
      band(.13f, 0, 0, len, 0xbd7150);
      return;
    }
    band(1, .947f, trim, max(1.f, round(len / ht * 8)));
    band(.947f, .772f, E, max(1.f, round(len / ht * (E == 79 ? 5 : 2))));
    band(.772f, .738f, 9, max(1.f, round(len / ht * 13)));
    bool wide = art == 59 || art == 312 || art == 414 || art == 391;
    band(.738f, .18f, art, max(1.f, round(len / ht * (wide ? .93f : 1.83f))));
    band(.18f, .112f, trim, max(1.f, round(len / ht * 7)));
    band(.112f, 0, 0, len, 0x9c4933);
  };
  for (int k : {-1, 1}) {
    V p{k * R, 0, k < 0 ? 0 : D}, a{0, 0, -k * D};
    panels(p, a, 0, base, k < 0 ? A : Bm);
    if (rise && trans)
      plane(p + V{0, h, 0}, a, {0, -rise, 0}, C, 2, 1);
  }
  float reps = sacred ? max(1.f, round(D / (R * 1.45f))) : D * .5f;
  if (roof == 1 || roof == 6 || trans) {
    grid(
        54, 28, C,
        [&](float u, float v) {
          float a = (u - .5f) * PI, y = base + rise * cos(a);
          return trans ? V{R * (2 * v - 1), y, .5f * D * (1 + sin(a))}
                       : V{R * sin(a), y, D * v};
        },
        sacred ? 2 : R, trans ? max(1.f, round(2 * R / D)) : reps);
  } else {
    float cap = roof == 4 ? .18f : roof == 7 ? .29f : rise ? .45f : 1;
    if (rise)
      for (int i = 0; i < 4; i++) {
        grid(
            24, 26, C,
            [&](float u, float v) {
              float a = 2 * u - 1, b = 1 - v * (1 - cap), y = base + rise * v;
              if (roof == 4) {
                y = base + rise * sin(PI * .5f * v);
                b = cos(PI * .5f * v) * .82f + .18f;
              }
              return V{R * b *
                           (i == 0   ? a
                            : i == 1 ? 1
                            : i == 2 ? -a
                                     : -1),
                       y,
                       D * .5f *
                           (1 + b * (i == 0   ? 1
                                     : i == 1 ? -a
                                     : i == 2 ? -1
                                              : a))};
            },
            2, 1);
      }
    if (cap)
      plane({-R * cap, h, D * .5f * (1 - cap)}, {2 * R * cap, 0, 0},
            {0, 0, D * cap}, C, 2, 2);
    if (roof == 7 || roof == 8)
      for (int k : {-1, 1})
        for (int j = -1; j <= 1; j++)
          box(j * .75f * R * cap, h - .06f * sc, D * (.5f + k * .25f * cap),
              .08f * sc, .06f * sc, .5f * D * cap, 1);
  }
  float L = R, F = R;
  if (pillar) {
    for (int k : {-1, 1}) {
      float w = k < 0 ? lw : rw, t = k < 0 ? lh : rh;
      w = w > 0 ? clamp(w, .16f * R, .59f * R) : R * .38f;
      t = t > 0 ? min(t, base * .96f) : min(base * .76f, 2.3f);
      float x = R - w;
      if (k < 0)
        L = x;
      else
        F = x;
      V p{k < 0 ? -R : x, t, D};
      panels({p.x, 0, D}, {w, 0, 0}, t, base - t, E);
      plane(p + V{0, 0, 2}, {w, 0, 0}, {0, -t, 0}, 0);
      for (float b : {x, R})
        plane({k * b, t, D}, {0, 0, 2}, {0, -t, 0}, Bm);
      plane(p, {w, 0, 0}, {0, 0, 2}, 0);
      box(k * (x - .021f * sc), 0, D - .018f * sc, .06f * sc, t, .056f * sc, 1);
    }
  }
  if (rise && !trans)
    plane({-R, h, D}, {2 * R, 0, 0}, {0, -rise, 0}, sacred ? E : 0,
          E == 79 ? 3 : 1, 1);
  float width = L + F, mid = (F - L) / 2;
  panels({-L, 0, D}, {width, 0, 0}, 0, base, A);
  aim = eye;
  if (kind == 0 || kind == 4) {
    domestic();
    return;
  }
  bool stand = kind == 7 || idx % 5 == 1;
  bool statue = pillar || kind == 6 || idx % 4 != 2;
  if (statue) {
    float s = min({width * (stand ? 1.19f : .951f), D * (stand ? 1.22f : .85f),
                   h * (stand ? .435f : .62f)});
    float plinth = min(h * .16f, s * .226f), z = D - s * .201f;
    float w = min(width, s * .99f);
    box(mid, 0, z, w, plinth, s * .51f, 2, 0xde9254);
    box(mid, .78f * plinth, z, w * 1.05f, .22f * plinth, s * .58f, 4);
    plane({mid - w / 2, .755f * plinth, z - .256f * s}, {w, 0, 0},
          {0, -.61f * plinth, 0}, trim, 4);
    float y = plinth + s * (stand ? .857f : .177f);
    buddha({mid, y, z}, s, stand);
    aim = y + .627f * s;
    for (int k : {-1, 1})
      lamp({mid + k * .403f * w, plinth, z - .24f * s}, s * .184f);
  } else {
    aim = .54f * base;
    box(0, 0, D * .91f, 1.28f * R, .37f * sc, D * .14f, 1);
    box(0, .37f * sc, D * .91f, 1.38f * R, .048f * sc, D * .17f, 4);
    for (int k = -2; k <= 2; k++)
      if (abs(k) == 2)
        lamp({k * R * .26f, .42f * sc, .91f * D}, sc * .47f);
      else
        pot({k * R * .31f, .42f * sc, D * .91f}, sc * (k ? .28f : .45f),
            0xad6528);
  }
  if (D > 1.5f)
    for (int k : {-1, 1})
      lamp({k * R * .84f, 0, D * (.32f + .1f * rnd())}, sc * .66f);
}
int main(int argc, char **argv) {
  if (argc < 3)
    return 2;
  for (int y = 0; y < H; y++)
    for (int x = 0; x < W; x++)
      vignette[y * W + x] =
          1.09f - .18f * (sq(x / (W * .5f) - 1) + sq(y / (H * .5f) - 1));
  ifstream file("jobs");
  while (file >> idx >> kind >> roof >> R >> D >> h >> wall >> lw >> lh >> rw >>
         rh >> A >> Bm >> C >> E) {
    if (idx < atoi(argv[1]) || idx > atoi(argv[2]))
      continue;
    R *= .5f;
    rng.seed(idx + 441);
    mesh.clear();
    triangles.clear();
    lamps.clear();
    room();
#ifdef PANORAMA
    // A speculative sunlit terrace and distant sandstone ridges beyond the
    // door.
    for (int k = 0; k < 3; ++k) {
      grid(
          320, 12, 0,
          [k](float u, float v) {
            float x = u * 100 - 50;
            float ridge = .09f + .06f * sin(x + idx) + .03f * sin(2.6f * x) +
                          .01f * cos(8 * x) + .08f * sin(.5f * x + k);
            return V{x, eye + (ridge + .105f * k - 1.3f * v) * (6 + 6 * k),
                     -6.f - 6 * k};
          },
          12, 1, k == 0 ? 0xffdbad : 0xffedda, 1.19f + k * .21f);
    }
    for (int k = -4; k <= 4; k++)
      box(k * 1.4f, 0, -2.36f, .115f, .98f, .115f, 1);
    for (float y : {.28f, .82f})
      box(0, y, -2.36f, 12, .087f, .115f, 1);
    shade();
    fill_n(vignette, N, 1.f);
    focal = W * .5f;
    V pos{0, eye, min(D * .19f, 1.3f)};
    for (float yaw : {0.f, PI * .5f, PI, -PI * .5f})
      render(pos, yaw, 0, 1, 2);
    for (float pitch : {PI * .5f, -PI * .5f})
      render(pos, 0, pitch, 1, 2);
#else
    shade();
    bool small = kind == 6 || D < .9f;
    int side = idx % 2 ? 1 : -1;
    focal = (445.f + 20.f * sin(idx)) * (W / 1024.f);
    for (int j = 0; j < (argc > 3 ? 1 : 108); j++) {
      float t = argc > 3 ? atof(argv[3]) : j / 107.f;
      float u = ease(.07f + t * .98f), turn = ease((t - .42f) / .58f);
      float z = (small ? -1.35f * R : -.92f) * (1 - u) +
                (small ? -.18f * R
                       : min(4.1f, D * (kind == 7 ? .18f
                                        : sacred  ? .315f
                                                  : .46f))) *
                    u;
      float step = min(.018f, .015f * eye) * sin(PI * t);
      float y = eye + step * sin(15 * PI * t);
      float x =
          side * min(R, .92f) * .136f * sin(PI * u) + step * sin(7.5f * PI * t);
      float yaw = -atan2(x, D - z) + side * turn *
                                         (small          ? .06f
                                          : !sacred      ? .45f
                                          : idx % 4 == 2 ? .79f
                                          : idx % 3 == 0 ? .38f
                                                         : .065f);
      float pitch =
          atan2(aim - y, D * .835f - z) * (.25f + .72f * ease(t * 1.4f));
      if (kind == 0 || kind == 4)
        pitch = -.17f * ease(t);
      else if (!small && idx % 4 == 0 && kind != 7)
        pitch += .48f * turn;
      float fade = .13f + .87f * ease(min(t, 1 - t) * 13);
      render({x, y, z}, yaw, pitch, fade, t * 6);
    }
#endif
  }
}
