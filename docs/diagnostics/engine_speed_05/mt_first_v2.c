/* Diagnostic specialization of the original experiment. Same MT19937 words.
 * Common four-word seed path; explicit wrap points avoid per-word branches.
 * prepare() must finish before first_random() is called; not release code.
 */
#include <stdint.h>
#include <string.h>
static uint32_t initial[624];
void prepare(void) {
    initial[0] = 19650218u;
    for (unsigned i=1;i<624;i++)
        initial[i] = 1812433253u*(initial[i-1]^(initial[i-1]>>30))+i;
}
static inline uint32_t temper(uint32_t x) {
    x ^= x>>11; x ^= (x<<7)&0x9d2c5680u;
    x ^= (x<<15)&0xefc60000u; return x^(x>>18);
}
static inline uint32_t twist(uint32_t a,uint32_t b,uint32_t c) {
    uint32_t y=(a&0x80000000u)|(b&0x7fffffffu);
    return c^(y>>1)^((0u-(y&1u))&0x9908b0dfu);
}
static inline uint32_t mix1(uint32_t old, uint32_t p, uint32_t key, unsigned j) {
    return (old^((p^(p>>30))*1664525u))+key+j;
}
static inline uint32_t mix2(uint32_t old, uint32_t p, unsigned i) {
    return (old^((p^(p>>30))*1566083941u))-i;
}
double first_random(uint64_t lo, uint64_t hi) {
    uint32_t k[4]={(uint32_t)lo,(uint32_t)(lo>>32),(uint32_t)hi,(uint32_t)(hi>>32)};
    unsigned n=4; while(n>1 && !k[n-1]) --n;
    uint32_t x[624]; memcpy(x,initial,sizeof x);
    if (n==4) {
        unsigned i=1;
        for(; i<=620; i+=4) {
            x[i]=mix1(x[i],x[i-1],k[0],0);
            x[i+1]=mix1(x[i+1],x[i],k[1],1);
            x[i+2]=mix1(x[i+2],x[i+1],k[2],2);
            x[i+3]=mix1(x[i+3],x[i+2],k[3],3);
        }
        /* 620 initial updates then three tail words and wrap to word one. */
        x[621]=mix1(x[621],x[620],k[0],0);
        x[622]=mix1(x[622],x[621],k[1],1);
        x[623]=mix1(x[623],x[622],k[2],2);
        x[1]=mix1(x[1],x[623],k[3],3);
    } else {
        unsigned j=0;
        for(unsigned i=1;i<624;i++) {
            x[i]=mix1(x[i],x[i-1],k[j],j);
            if(++j==n)j=0;
        }
        x[1]=mix1(x[1],x[623],k[j],j);
    }
    /* The second pass starts at word two; its final update wraps to one. */
    for(unsigned i=2;i<624;i++) x[i]=mix2(x[i],x[i-1],i);
    x[1]=mix2(x[1],x[623],1);
    uint32_t a=temper(twist(0x80000000u,x[1],x[397]))>>5;
    uint32_t b=temper(twist(x[1],x[2],x[398]))>>6;
    return (a*67108864.0+b)*(1.0/9007199254740992.0);
}
