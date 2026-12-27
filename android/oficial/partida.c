/* Carregado junto do PICO-8 (LD_PRELOAD). O Android mata o programa que faz uma chamada ao sistema fora da lista dele (sinal SIGSYS); a
   biblioteca C do Linux ainda usa algumas antigas. Aqui o sinal e' tratado: faz a chamada irma, que e' permitida, ou responde "nao existe". */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <string.h>
#include <sys/syscall.h>
#include <time.h>
#include <ucontext.h>
#include <unistd.h>
#ifdef __arm__
#define ARG(n) ((long)u->uc_mcontext.arm_r##n)
#define VOLTA(v) (u->uc_mcontext.arm_r0 = (unsigned long)(v))
static long chama(long n, long a, long b, long c, long d, long e) {
    register long r7 __asm__("r7") = n; register long r0 __asm__("r0") = a, r1 __asm__("r1") = b, r2 __asm__("r2") = c, r3 __asm__("r3") = d, r4 __asm__("r4") = e;
    __asm__ volatile("svc 0" : "+r"(r0) : "r"(r7), "r"(r1), "r"(r2), "r"(r3), "r"(r4) : "memory", "cc"); return r0;
}
#else        /* i386: so para a TV simulada */
#define R(x) u->uc_mcontext.gregs[REG_##x]
#define ARG0 R(EBX)
#define VOLTA(v) (R(EAX) = (int)(v))
static long chama(long n, long a, long b, long c, long d, long e) { long r; __asm__ volatile("int $0x80" : "=a"(r) : "0"(n), "b"(a), "c"(b), "d"(c), "S"(d), "D"(e) : "memory"); return r; }
#endif
static void trata(int s, siginfo_t *i, void *c) {
    ucontext_t *u = c; long r = -ENOSYS, a, b;
#ifdef __arm__
    a = ARG(0); b = ARG(1);
#else
    a = R(EBX); b = R(ECX);
#endif
    (void)s;
    switch (i->si_syscall) {
    case __NR_rmdir: r = chama(__NR_unlinkat, AT_FDCWD, a, AT_REMOVEDIR, 0, 0); break;
    case __NR_chmod: r = chama(__NR_fchmodat, AT_FDCWD, a, b, 0, 0); break;
    case __NR_set_robust_list: r = 0; break;
#ifdef __NR_time
    case __NR_time: { struct timespec t; r = chama(__NR_clock_gettime, CLOCK_REALTIME, (long)&t, 0, 0, 0); if (!r) { r = (long)t.tv_sec; if (a) *(time_t *)a = t.tv_sec; } break; }
#endif
    default: break;
    }
    VOLTA(r);
}
__attribute__((constructor)) static void liga(void) { struct sigaction a; memset(&a, 0, sizeof a); a.sa_sigaction = trata; a.sa_flags = SA_SIGINFO | SA_NODEFER | SA_RESTART; sigaction(SIGSYS, &a, NULL); }
