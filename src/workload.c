#define _POSIX_C_SOURCE 200809L

#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <errno.h>
#include <string.h>
#include <time.h>
#include <sys/resource.h>

#define MAX_MEMORY_MB 512
#define MAX_DURATION 60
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

// Get monotonic time in seconds
double get_time(void)
{
    struct timespec ts;

    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) {
        perror("clock_gettime");
        exit(EXIT_FAILURE);
    }

    return ts.tv_sec + ts.tv_nsec / 1e9;
}

// Collect resource usage
struct rusage get_usage(void)
{
    struct rusage usage;

    if (getrusage(RUSAGE_SELF, &usage) != 0) {
        perror("getrusage");
        exit(EXIT_FAILURE);
    }

    return usage;
}

int main(int argc, char *argv[])
{
    if (argc != 6) {
        fprintf(stderr,
            "Usage: %s <memory_mb> <duration> "
            "<mode> <stride> <working_set_mb>\n",
            argv[0]);

        return EXIT_FAILURE;
    }

    long memory_mb = parse_argument(argv[1], MAX_MEMORY_MB);
    long duration = parse_argument(argv[2], MAX_DURATION);
    const char *mode = argv[3];
    long stride = parse_argument(argv[4], MAX_STRIDE);
    long working_set_mb = parse_argument(argv[5], MAX_MEMORY_MB);

    // Validate parameters
    if (memory_mb == -1 || duration == -1 ||
        stride == -1 || working_set_mb == -1) {
        fprintf(stderr, "Error: Invalid numeric arguments.\n");
        return EXIT_FAILURE;
    }

    if (working_set_mb > memory_mb) {
        fprintf(stderr,
            "Error: Working set exceeds allocated memory.\n");
        return EXIT_FAILURE;
    }

    int sequential = strcmp(mode, "sequential") == 0;
    int random_mode = strcmp(mode, "random") == 0;
    int hot_mode = strcmp(mode, "hot") == 0;

    int phased = strcmp(mode, "phased") == 0;
    if (phased && (duration < 3 || duration % 3 != 0 || working_set_mb < 8)) {
        fprintf(stderr, "phased requires duration divisible by 3 and working set >= 8 MiB.\n");
        return EXIT_FAILURE;
    }
    if (!sequential && !random_mode && !hot_mode && !phased) {
        fprintf(stderr,
            "Error: Mode must be sequential, random, hot or phased.\n");
        return EXIT_FAILURE;
    }

    if (!sequential && stride != 1) {
        fprintf(stderr,
            "Error: Use stride 1 for random, hot and phased modes.\n");
        return EXIT_FAILURE;
    }

    long page_size = sysconf(_SC_PAGESIZE);

    if (page_size <= 0) {
        fprintf(stderr, "Cannot determine page size.\n");
        return EXIT_FAILURE;
    }

    size_t memory_size = (size_t)memory_mb * MIB;
    size_t working_size = (size_t)working_set_mb * MIB;
    size_t total_pages = memory_size / page_size;
    size_t working_pages = working_size / page_size;

    if (working_pages == 0 || (size_t)stride > working_pages) {
        fprintf(stderr, "Error: Invalid stride or working set.\n");
        return EXIT_FAILURE;
    }

    printf("=== Memory Workload Generator ===\n");
    printf("PID: %d\n", getpid());
    printf("Memory: %ld MiB\n", memory_mb);
    printf("Duration: %ld seconds\n", duration);
    printf("Mode: %s\n", mode);
    printf("Stride: %ld pages\n", stride);
    printf("Working set: %ld MiB\n", working_set_mb);
    printf("Page size: %ld bytes\n", page_size);
    printf("Total pages: %zu\n", total_pages);
    printf("Working pages: %zu\n", working_pages);

    if (!getenv("TOPIC6_INDEX")) alarm((unsigned int)duration + 5);
    struct rusage before = get_usage();

    // Allocate page-aligned memory
    void *buffer = NULL;

    int result = posix_memalign(
        &buffer, (size_t)page_size, memory_size
    );

    if (result != 0) {
        fprintf(stderr, "Allocation failed: %s\n",
                strerror(result));
        return EXIT_FAILURE;
    }

    volatile unsigned char *memory = buffer;

    // Initialize all allocated pages
    for (size_t i = 0; i < total_pages; i++) {
        memory[i * page_size] = 1;
    }

    struct rusage initialized = get_usage();

    printf("\nMemory initialized successfully.\n");
    printf("Running workload...\n");
    fflush(stdout);

    // Fixed seed for reproducible access patterns
    const char *index = getenv("TOPIC6_INDEX");
    unsigned seed = 42u + (index ? (unsigned)atoi(index) : 0u);
    srand(seed);
    FILE *trace = NULL;
    char path[1024], cap[1024];
    const char *dir = getenv("TOPIC6_DIR");
    if (dir) {
        if (strlen(dir) > 950) return EXIT_FAILURE;
        snprintf(path, sizeof path, "%s/worker-%ld.csv", dir, (long)getpid());
        snprintf(cap, sizeof cap, "%s/reduce", dir);
        trace = fopen(path, "wx");
        if (!trace) { perror("trace"); return EXIT_FAILURE; }
        fprintf(trace, "mono_s,phase,pages,ops,batch_us,seed\n");
    }

    unsigned long long accesses = 0;

    size_t page = 0;
    size_t offset = 0;

    // Hot region occupies 10% of working pages
    size_t hot_pages = working_pages / 10;

    if (hot_pages == 0) {
        hot_pages = 1;
    }

    double start = get_time();
    const size_t full_pages = working_pages;
    const char *names[] = {"Normal", "Intensive", "Recovery"};
    int phases = phased ? 3 : 1;
    for (int p = 0; p < phases; p++) {
        if (phased) {
            sequential = (p != 1);
            random_mode = (p == 1);
            working_pages = sequential ? full_pages / 8 : full_pages;
            page = offset = 0;
        }
        unsigned long long previous = accesses;
        struct rusage r0 = get_usage();
        double t0 = get_time();
        double end = t0 + duration / phases;

        const size_t nominal = working_pages;
        double last = t0;
        if (trace) {
            fprintf(trace, "%.9f,%d,%zu,%llu,,%u\n", t0,p+1,nominal,accesses,seed);
            fflush(trace);
        }
        double now = get_time();
        while (now < end) {
            double batch_start = now;
    
            for (int batch = 0; batch < 128; batch++) {
    
                size_t selected_page;
    
                // Sequential access with configurable stride
                if (sequential) {
                    selected_page = page;
    
                    page += (size_t)stride;
    
                    if (page >= working_pages) {
                        offset = (offset + 1) % (size_t)stride;
                        page = offset;
                    }
                }
    
                // Uniform random access
                else if (random_mode) {
                    selected_page = (size_t)rand() % working_pages;
                }
    
                // Hot locality: 90% of accesses target
                // the first 10% of working pages
                else {
                    if (rand() % 100 < 90) {
                        selected_page = (size_t)rand() % hot_pages;
                    } else {
                        selected_page = (size_t)rand() % working_pages;
                    }
                }
    
                // Read and modify one byte in the selected page
                memory[selected_page * page_size]++;
    
                accesses++;
            }
            now = get_time();
            if (trace && (now-last >= 0.1 || now >= end)) {
                if (fprintf(trace, "%.9f,%d,%zu,%llu,%.3f,%u\n", now, p+1,
                            working_pages, accesses, (now-batch_start)*1e6, seed) < 0 ||
                    fflush(trace)) return EXIT_FAILURE;
                last = now;
                // Keep every worker active. Only change the next address range.
                size_t next = access(cap, F_OK)==0 && nominal > full_pages/8
                              ? full_pages/8 : nominal;
                if (next < (size_t)stride) next = (size_t)stride;
                if (next != working_pages) {
                    working_pages = next;
                    hot_pages = working_pages/10 ? working_pages/10 : 1;
                    page = offset = 0;
                }
                now = get_time();
            }
        }

        if (phased) {
            double dt = get_time() - t0;
            struct rusage r1 = get_usage();
            printf("PHASE pid=%ld phase=%d name=%s mode=%s ws_pages=%zu "
                   "ws_MiB=%.3f seconds=%.6f accesses=%llu rate=%.2f "
                   "minor=%ld major=%ld\n",
                   (long)getpid(), p+1, names[p], sequential ? "sequential" : "random",
                   working_pages, working_pages * (double)page_size / 1048576.0,
                   dt, accesses-previous, (accesses-previous)/dt,
                   r1.ru_minflt-r0.ru_minflt, r1.ru_majflt-r0.ru_majflt);
            fflush(stdout);
        }
    }

    double elapsed = get_time() - start;

    struct rusage after = get_usage();

    // Report experimental results
    printf("\n=== Experiment Results ===\n");

    printf("Elapsed time: %.4f seconds\n", elapsed);

    printf("Total accesses: %llu\n", accesses);

    printf("Accesses per second: %.2f\n",
           accesses / elapsed);

    printf("Initialization minor faults: %ld\n",
           initialized.ru_minflt - before.ru_minflt);

    printf("Workload minor faults: %ld\n",
           after.ru_minflt - initialized.ru_minflt);

    printf("Workload major faults: %ld\n",
           after.ru_majflt - initialized.ru_majflt);

    printf("Peak RSS: %.2f MiB\n",
           after.ru_maxrss / 1024.0);

    if (trace && fclose(trace)) return EXIT_FAILURE;
    free(buffer);

    printf("Memory released successfully.\n");

    return EXIT_SUCCESS;
}
