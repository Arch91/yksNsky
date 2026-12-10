#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <strings.h>
#include <dirent.h>
#include <sys/stat.h>

static uint64_t total_files = 0;
static uint64_t non_dxt_count = 0;
static uint64_t no_mips_count = 0;
static uint64_t over_1024_count = 0;
static uint64_t rect_count = 0;
static uint64_t broken_count = 0;

static uint32_t read_le32(const uint8_t *p) {
    return ((uint32_t)p[0])       |
           ((uint32_t)p[1] << 8)  |
           ((uint32_t)p[2] << 16) |
           ((uint32_t)p[3] << 24);
}

static int is_dds(const char *filename) {
    size_t len = strlen(filename);
    return (len >= 4 && strcasecmp(filename + len - 4, ".dds") == 0);
}

static void check_dds_file(const char *filepath, uint64_t file_size) {
    FILE *f = fopen(filepath, "rb");
    if (!f) {
        printf("[OPEN ERROR] %s\n", filepath);
        return;
    }

    uint8_t hdr[128];
    size_t n = fread(hdr, 1, sizeof(hdr), f);
    fclose(f);

    if (n < sizeof(hdr)) {
        broken_count++;
        printf("[BROKEN < 128B] %s\n", filepath);
        return;
    }

    // Проверка сигнатуры "DDS " (44 44 53 20)
    if (hdr[0] != 0x44 || hdr[1] != 0x44 || hdr[2] != 0x53 || hdr[3] != 0x20) {
        broken_count++;
        printf("[NOT DDS] %s (magic: %02X %02X %02X %02X)\n",
               filepath, hdr[0], hdr[1], hdr[2], hdr[3]);
        return;
    }

    total_files++;

    uint32_t height    = read_le32(&hdr[12]);
    uint32_t width     = read_le32(&hdr[16]);
    uint32_t mip_count = read_le32(&hdr[28]);
    uint32_t pf_flags  = read_le32(&hdr[80]);
    uint32_t fourcc    = read_le32(&hdr[84]);
    uint32_t bits      = read_le32(&hdr[88]);

    // 1. Проверка формата сжатия (DXT1 = 0x31545844, DXT3 = 0x33545844, DXT5 = 0x35545844)
    int is_dxt1 = (fourcc == 0x31545844);
    int is_dxt3 = (fourcc == 0x33545844);
    int is_dxt5 = (fourcc == 0x35545844);

    if (!is_dxt1 && !is_dxt3 && !is_dxt5) {
        non_dxt_count++;
        char fcc_str[5] = {
            (char)(fourcc & 0xFF),
            (char)((fourcc >> 8) & 0xFF),
            (char)((fourcc >> 16) & 0xFF),
            (char)((fourcc >> 24) & 0xFF),
            '\0'
        };
        printf("[NON-DXT] %s -> %ux%u, mips=%u, flags=0x%X, fourcc='%s' (0x%08X), bits=%u\n",
               filepath, width, height, mip_count, pf_flags,
               (fourcc ? fcc_str : "NONE"), fourcc, bits);
    }

    // 2. Проверка наличия мипмапов
    if (mip_count <= 1) {
        no_mips_count++;
        printf("[NO MIPS] %s -> %ux%u, mips=%u\n", filepath, width, height, mip_count);
    }

    // 3. Разрешения > 1024
    if (width > 1024 || height > 1024) {
        over_1024_count++;
        printf("[SIZE > 1024] %s -> %ux%u\n", filepath, width, height);
    }

    // 4. Прямоугольники
    if (width != height) {
        rect_count++;
    }
}

static void scan_dir(const char *base_path) {
    DIR *dir = opendir(base_path);
    if (!dir) return;

    struct dirent *entry;
    char full_path[4096];
    struct stat st;

    while ((entry = readdir(dir)) != NULL) {
        if (strcmp(entry->d_name, ".") == 0 || strcmp(entry->d_name, "..") == 0) {
            continue;
        }

        snprintf(full_path, sizeof(full_path), "%s/%s", base_path, entry->d_name);

        if (stat(full_path, &st) == 0) {
            if (S_ISDIR(st.st_mode)) {
                scan_dir(full_path);
            } else if (S_ISREG(st.st_mode) && is_dds(entry->d_name)) {
                check_dds_file(full_path, (uint64_t)st.st_size);
            }
        }
    }
    closedir(dir);
}

int main(int argc, char **argv) {
    const char *start_dir = (argc > 1) ? argv[1] : ".";
    scan_dir(start_dir);

    printf("----------------------------------------------------------------------\n");
    printf("Total .dds scanned:   %llu\n", (unsigned long long)total_files);
    printf("Non-DXT (RGBA/etc):   %llu\n", (unsigned long long)non_dxt_count);
    printf("No mipmaps (<=1):     %llu\n", (unsigned long long)no_mips_count);
    printf("Size > 1024:          %llu\n", (unsigned long long)over_1024_count);
    printf("Rectangle (W != H):   %llu\n", (unsigned long long)rect_count);
    printf("Broken / Not DDS:     %llu\n", (unsigned long long)broken_count);
    return 0;
}
