/* The Machine's match simulator (10 Dec 2026).

   One simulated match is played minute by minute, 47 minutes and 48 (stoppage included). Every minute each
   side may score, win a corner, be booked or sent off, at the rates the brain read for this match, shaped by
   what real matches do (94,000 since 2015: 44% of goals in the first half; bookings and red cards later) and
   by the game state: from the hour a team a goal down pushes (more goals, more corners) and the leader sits
   deeper; a side down to ten loses a share of its threat and gives some to the other.

   run()      plays n matches, writes each one's ten stats (hg ag hg1 ag1 hc ac hy ay hr ar)
   tally()    settles every market (markets_gen.c) on every simulated match, counted per story

   Build: gcc -O3 -march=native -shared -fPIC -o libsim.so engine.c  (machine/sim/__init__.py does it) */
#include <stdint.h>
#include <math.h>
#include "markets_gen.c"

static uint64_t s[4];
static inline uint64_t rotl(const uint64_t x, int k) { return (x << k) | (x >> (64 - k)); }
static inline uint64_t next(void) {                 /* xoshiro256** */
    const uint64_t r = rotl(s[1] * 5, 7) * 9, t = s[1] << 17;
    s[2] ^= s[0]; s[3] ^= s[1]; s[1] ^= s[2]; s[0] ^= s[3]; s[2] ^= t; s[3] = rotl(s[3], 45);
    return r;
}
static inline double u01(void) { return (next() >> 11) * 0x1.0p-53; }
static void seed(uint64_t x) {
    for (int i = 0; i < 4; i++) { x += 0x9e3779b97f4a7c15ULL; uint64_t z = x;
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL; z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL; s[i] = z ^ (z >> 31); }
}
static inline int pois(double lam) {                  /* small rates: inversion */
    double L = exp(-lam), p = 1.0; int k = 0;
    do { k++; p *= u01(); } while (p > L);
    return k - 1;
}

/* p: lh la (goals per 90), ch ca (corners), yh ya (yellows), rh ra (red cards), tempo */
void run(int n, const double *p, uint64_t sd, int16_t *out) {
    seed(sd);
    const double lh = p[0], la = p[1], ch = p[2], ca = p[3], yh = p[4], ya = p[5], rh = p[6], ra = p[7], tempo = p[8];
    for (int i = 0; i < n; i++) {
        int hg = 0, ag = 0, hg1 = 0, ag1 = 0, hc = 0, ac = 0, hy = 0, ay = 0, hr = 0, ar = 0;
        for (int m = 0; m < 95; m++) {
            const int second = m >= 47, late = m >= 60;
            double gh = lh * tempo * (second ? 0.559 / 48 : 0.441 / 47), ga = la * tempo * (second ? 0.559 / 48 : 0.441 / 47);
            double kh = ch / 95, ka = ca / 95;
            const int d = hg - ag;
            if (late && d == 1) { gh *= 0.90; ga *= 1.15; ka *= 1.20; }
            else if (late && d == -1) { ga *= 0.90; gh *= 1.15; kh *= 1.20; }
            else if (late && d >= 2) { gh *= 0.95; ga *= 1.05; ka *= 1.10; }
            else if (late && d <= -2) { ga *= 0.95; gh *= 1.05; kh *= 1.10; }
            if (hr) { gh *= 0.70; kh *= 0.80; ga *= 1.20; }
            if (ar) { ga *= 0.70; ka *= 0.80; gh *= 1.20; }
            const int a = pois(gh), b = pois(ga);
            hg += a; ag += b; if (!second) { hg1 += a; ag1 += b; }
            hc += pois(kh); ac += pois(ka);
            const double yw = second ? 1.2 / 95 : 0.8 / 95, rw = second ? 1.4 / 95 : 0.6 / 95;
            hy += pois(yh * yw); ay += pois(ya * yw);
            if (!hr && u01() < rh * rw) hr = 1;
            if (!ar && u01() < ra * rw) ar = 1;
        }
        int16_t *o = out + 10 * i;
        o[0] = hg; o[1] = ag; o[2] = hg1; o[3] = ag1; o[4] = hc; o[5] = ac; o[6] = hy; o[7] = ay; o[8] = hr; o[9] = ar;
    }
}

/* Settle every market on n simulated matches. story[i] in [0, ns): counts per story (win and refund). */
void tally(int n, const int16_t *st, const int32_t *story, int ns, int32_t *win, int32_t *push) {
    unsigned char W[N_MARKETS], P[N_MARKETS];
    for (int i = 0; i < n; i++) {
        const int16_t *x = st + 10 * i;
        eval_markets(x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7], x[8], x[9], W, P);
        int32_t *w = win + (int64_t)story[i] * N_MARKETS, *q = push + (int64_t)story[i] * N_MARKETS;
        for (int j = 0; j < N_MARKETS; j++) { w[j] += W[j]; q[j] += P[j]; }
    }
}

int n_markets(void) { return N_MARKETS; }
