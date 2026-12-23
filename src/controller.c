#define _POSIX_C_SOURCE 200809L

#include <stdio.h>
#include <sys/prctl.h>
#include <signal.h>
#include <time.h>

static volatile sig_atomic_t stopping;
static void request_stop(int sig) { stopping = sig; }
#include <stdlib.h>
#include <unistd.h>
#include <string.h>
#include <errno.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <sys/resource.h>

#define MAX_PROCESSES 4
#define MAX_TOTAL_MEMORY_MB 512
#define MAX_DURATION 30
#define MAX_STRIDE 1024
#define MIB (1024UL * 1024UL)

// Validate numeric arguments
long parse_argument(const char *input, long max_value)
{
    char *end;
    errno = 0;

    long value = strtol(input, &end, 10);

    if (errno != 0 || end == input || *end != '\0' ||
        value <= 0 || value > max_value) {
        return -1;
    }

    return value;
}

// Stop and collect workers after a fork failure
void cleanup_workers(pid_t workers[], int count)
{
    for (int i = 0; i < count; i++) {
        if (workers[i] > 0) kill(workers[i], SIGKILL);
    }

    for (int i = 0; i < count; i++) {
        if (workers[i] <= 0) continue;
        while (waitpid(workers[i], NULL, 0) == -1 &&
               errno == EINTR) {
        }
    }
}

int main(int argc, char *argv[])
{
    if (argc != 7) {
        fprintf(stderr,
            "Usage: %s <processes> <memory_mb> "
            "<duration> <mode> <stride> "
            "<working_set_mb>\n", argv[0]);

        return EXIT_FAILURE;
    }

    long processes = parse_argument(
        argv[1], MAX_PROCESSES
    );

    long memory_mb = parse_argument(
        argv[2], MAX_TOTAL_MEMORY_MB
    );

    long duration = parse_argument(
        argv[3], MAX_DURATION
    );

    const char *mode = argv[4];

    long stride = parse_argument(
        argv[5], MAX_STRIDE
    );

    long working_set = parse_argument(
        argv[6], MAX_TOTAL_MEMORY_MB
    );

    // Validate numeric inputs
    if (processes == -1 || memory_mb == -1 ||
        duration == -1 || stride == -1 ||
        working_set == -1) {

        fprintf(stderr,
            "Error: Invalid arguments or safety limit exceeded.\n");

        return EXIT_FAILURE;
    }

    // Validate access mode
    if (strcmp(mode, "sequential") != 0 &&
        strcmp(mode, "random") != 0 &&
        strcmp(mode, "hot") != 0 && strcmp(mode, "phased") != 0) {

        fprintf(stderr, "Error: Invalid access mode.\n");
        return EXIT_FAILURE;
    }

    if (strcmp(mode, "sequential") != 0 && stride != 1) {
        fprintf(stderr,
            "Error: Random, hot and phased modes require stride 1.\n");
        return EXIT_FAILURE;
    }

    if (strcmp(mode, "phased") == 0 &&
        (duration < 3 || duration % 3 != 0 || working_set < 8)) {
        fprintf(stderr, "phased requires duration divisible by 3 and working set >= 8 MiB.\n");
        return EXIT_FAILURE;
    }

    // Validate working set
    if (working_set > memory_mb) {
        fprintf(stderr,
            "Error: Working set exceeds allocated memory.\n");

        return EXIT_FAILURE;
    }

    // Check total memory budget
    long total_memory = processes * memory_mb;

    if (total_memory > MAX_TOTAL_MEMORY_MB) {
        fprintf(stderr,
            "Error: Total memory request is %ld MiB.\n"
            "Maximum allowed memory is %d MiB.\n",
            total_memory, MAX_TOTAL_MEMORY_MB);

        return EXIT_FAILURE;
    }

    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0 || (size_t)stride > working_set * MIB / page_size) {
        fprintf(stderr, "Error: Stride exceeds working pages.\n");
        return EXIT_FAILURE;
    }
    struct sigaction action = {.sa_handler = request_stop};
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGINT, &action, NULL) || sigaction(SIGTERM, &action, NULL) ||
        sigaction(SIGHUP, &action, NULL) || sigaction(SIGALRM, &action, NULL))
        return EXIT_FAILURE;
    pid_t parent = getpid();
    alarm((unsigned int)duration + 7);
    // Check workload executable
    if (access("./bin/workload", X_OK) != 0) {
        perror("Cannot execute workload");
        return EXIT_FAILURE;
    }

    pid_t workers[MAX_PROCESSES];

    int created = 0;
    int successful = 0;
    int failed = 0;

    printf("=== Memory Workload Controller ===\n");
    printf("Controller PID: %d\n", getpid());
    printf("Number of processes: %ld\n", processes);
    printf("Memory per process: %ld MiB\n", memory_mb);
    printf("Total requested memory: %ld MiB\n", total_memory);
    printf("Duration: %ld seconds\n", duration);
    printf("Access mode: %s\n", mode);
    printf("Stride: %ld pages\n", stride);
    printf("Working set per process: %ld MiB\n",
           working_set);

    fflush(stdout);

    // Create worker processes
    for (int i = 0; i < processes; i++) {

        fflush(stdout);

        if (stopping) {
            cleanup_workers(workers, created);
            return EXIT_FAILURE;
        }
        pid_t pid = fork();

        if (pid < 0) {
            perror("fork failed");
            cleanup_workers(workers, created);
            return EXIT_FAILURE;
        }

        if (pid == 0) {

            // Cover the race between fork and registering the parent death signal.
            if (prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != parent) _exit(126);
            signal(SIGALRM, SIG_DFL);
            char index[12];
            snprintf(index, sizeof index, "%d", i);
            if (setenv("TOPIC6_INDEX", index, 1)) _exit(126);

            // Limit virtual address space,
            // including extra space for libraries
            rlim_t limit = (memory_mb + 32) * MIB;

            struct rlimit memory_limit = {
                .rlim_cur = limit,
                .rlim_max = limit
            };

            if (setrlimit(RLIMIT_AS, &memory_limit) != 0) {
                perror("setrlimit");
                _exit(EXIT_FAILURE);
            }

            // Worker runtime safeguard
            alarm((unsigned int)duration + 5);

            execl("./bin/workload",
                  "workload",
                  argv[2],
                  argv[3],
                  argv[4],
                  argv[5],
                  argv[6],
                  (char *)NULL);

            // Only reached if exec fails
            perror("execl failed");
            _exit(127);
        }

        // Parent process
        workers[created++] = pid;

        printf("[Controller] Worker %d created. PID: %d\n",
               i + 1, pid);

        fflush(stdout);
    }

    printf("\n[Controller] All workers launched.\n");
    fflush(stdout);

    // Nonblocking reap makes shutdown independent of which worker exits first.
    while (successful < created && !stopping) {
        int status;
        pid_t done = waitpid(-1, &status, WNOHANG);
        if (done < 0 && errno == EINTR) continue;
        if (done < 0) { perror("waitpid"); break; }
        if (done == 0) {
            const struct timespec tick = {0, 20000000};
            nanosleep(&tick, NULL);
            continue;
        }
        for (int i = 0; i < created; i++)
            if (workers[i] == done) workers[i] = 0;
        if (!WIFEXITED(status) || WEXITSTATUS(status)) {
            fprintf(stderr, "Worker %ld failed, wait status %d\n", (long)done, status);
            break;
        }
        successful++;
    }
    alarm(0);
    if (successful < created) {
        cleanup_workers(workers, created);
        failed = created - successful;
    }
    // Final summary
    printf("\n=== Controller Summary ===\n");
    printf("Workers created: %d\n", created);
    printf("Successful workers: %d\n", successful);
    printf("Failed workers: %d\n", failed);
    printf("Total requested memory: %ld MiB\n",
           total_memory);

    printf("Controller finished.\n");

    return failed == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
