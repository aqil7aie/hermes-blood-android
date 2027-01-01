#define _GNU_SOURCE
#include <errno.h>
#include <stddef.h>
#include <sys/syscall.h>
#include <unistd.h>

/* bionic exposes copy_file_range only from API 34; the kernel syscall is
 * older. Fall back to a plain copy when the syscall is unavailable. */
ssize_t copy_file_range(int fd_in, long long *off_in, int fd_out,
                        long long *off_out, size_t len, unsigned int flags) {
#ifdef SYS_copy_file_range
    ssize_t r = (ssize_t)syscall(SYS_copy_file_range, fd_in, off_in, fd_out,
                                 off_out, len, flags);
    if (r >= 0) return r;
    if (errno != ENOSYS && errno != EINVAL && errno != EXDEV && errno != EPERM)
        return -1;
#endif
    if (flags != 0) { errno = EINVAL; return -1; }
    char buf[65536];
    size_t want = len < sizeof(buf) ? len : sizeof(buf);
    ssize_t n;
    if (off_in) n = pread(fd_in, buf, want, (off_t)*off_in);
    else n = read(fd_in, buf, want);
    if (n <= 0) return n;
    ssize_t w;
    if (off_out) w = pwrite(fd_out, buf, (size_t)n, (off_t)*off_out);
    else w = write(fd_out, buf, (size_t)n);
    if (w > 0) {
        if (off_in) *off_in += w;
        if (off_out) *off_out += w;
    }
    return w;
}
