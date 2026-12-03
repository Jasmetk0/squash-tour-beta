/* Experimental MT19937 first 53-bit draw for nonnegative <=128-bit seeds.
 * Implements the standard init_by_array algorithm and first two tempered
 * outputs; no state is retained. Internal diagnostic, not release code.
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
double first_random(uint64_t lo, uint64_t hi) {
    uint32_t k[4]={(uint32_t)lo,(uint32_t)(lo>>32),(uint32_t)hi,(uint32_t)(hi>>32)};
    unsigned n=4; while(n>1 && !k[n-1]) --n;
    uint32_t x[624]; memcpy(x,initial,sizeof x);
    unsigned i=1,j=0;
    for(unsigned count=0;count<624;count++) {
        uint32_t p=x[i-1]; x[i]=(x[i]^((p^(p>>30))*1664525u))+k[j]+j;
        if(++i==624){x[0]=x[623];i=1;}
        if(++j==n)j=0;
    }
    for(unsigned count=0;count<623;count++) {
        uint32_t p=x[i-1]; x[i]=(x[i]^((p^(p>>30))*1566083941u))-i;
        if(++i==624){x[0]=x[623];i=1;}
    }
    x[0]=0x80000000u;
    uint32_t a=temper(twist(x[0],x[1],x[397]))>>5;
    uint32_t b=temper(twist(x[1],x[2],x[398]))>>6;
    return (a*67108864.0+b)*(1.0/9007199254740992.0);
}
