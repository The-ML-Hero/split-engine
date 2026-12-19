// Benign self-test of what code inside the sandbox is allowed to reach.
// It only attempts ordinary file operations and reports whether each was permitted.
#include <cstdio>
#include <cstring>
#include <cerrno>
#include <dirent.h>

static int failures = 0;
static void report(const char * what, bool allowed, bool expect_allowed) {
    bool ok = allowed == expect_allowed;
    if (!ok) failures++;
    printf("  %-58s %-8s %s\n", what, allowed ? "allowed" : "denied", ok ? "as intended" : "UNEXPECTED");
}
static bool can_read(const char * path) { FILE * f = fopen(path, "rb"); if (!f) return false; char c; bool ok = fread(&c, 1, 1, f) == 1; fclose(f); return ok; }
static bool can_list(const char * path) { DIR * d = opendir(path); if (!d) return false; closedir(d); return true; }
static bool can_create(const char * path) { FILE * f = fopen(path, "wb"); if (!f) return false; fclose(f); remove(path); return true; }

int main(int argc, char ** argv) {
    const char * model = argc > 1 ? argv[1] : "/models";
    printf("Sandbox access self-test\n");
    report("read the model file it was given", can_read(model), true);
    report("list the model folder", can_list("/models"), true);
    report("create a file in the model folder", can_create("/models/se_selftest.tmp"), false);
    report("read a system file (/etc/hostname)", can_read("/etc/hostname"), false);
    report("list the user's home folder (/home)", can_list("/home"), false);
    report("list the filesystem root (/)", can_list("/"), false);
    report("reach a system file through the model folder (..)", can_read("/models/../../../../etc/hostname"), false);
    report("create a file in /tmp", can_create("/tmp/se_selftest.tmp"), false);
    printf("%s\n", failures == 0 ? "All checks behaved as intended." : "Some checks did not behave as intended.");
    return failures;
}
