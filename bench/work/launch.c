// launch OUTFILE PROGRAM : runs it, writes what it prints to OUTFILE, and prints wall time, user+system time (seconds) and peak memory (MB).
// Small itself, because the peak of a child begins with that of the process that started it.
#include <fcntl.h>
#include <stdio.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc < 3) return 2;
    struct timespec a, b;
    clock_gettime(CLOCK_MONOTONIC, &a);
    pid_t p = vfork();
    if (p == 0) {
        int f = open(argv[1], O_WRONLY | O_CREAT | O_TRUNC, 0600);
        if (f < 0 || dup2(f, 1) < 0) _exit(126);
        execv(argv[2], argv + 2);
        _exit(127);
    }
    int st;
    struct rusage u;
    if (p < 0 || wait4(p, &st, 0, &u) < 0) return 2;
    clock_gettime(CLOCK_MONOTONIC, &b);
    printf("%.6f %.6f %.2f\n", (double)(b.tv_sec - a.tv_sec) + (double)(b.tv_nsec - a.tv_nsec) / 1e9,
           (double)(u.ru_utime.tv_sec + u.ru_stime.tv_sec) + (double)(u.ru_utime.tv_usec + u.ru_stime.tv_usec) / 1e6, (double)u.ru_maxrss / 1024);
    return WIFEXITED(st) ? WEXITSTATUS(st) : 1;
}
