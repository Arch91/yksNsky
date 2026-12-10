#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <strings.h>
#include <dirent.h>
#include <sys/stat.h>

static uint64_t total_files = 0;
static uint64_t non_1024_count = 0;
static uint64_t rect_count = 0;
static uint64_t rgba_count = 0;
static uint64_t byte04_mismatch = 0;

static uint64_t lvl3_total = 0;
static uint64_t lvl3_non_1024 = 0;
static uint64_t lvl3_ratio_mismatch = 0;

static uint64_t lvl2_total = 0;
static uint64_t lvl2_bad_slots = 0;

static uint64_t lvl1_total = 0;
static uint64_t lvl1_bad_slots = 0;
static uint64_t lvl1_big_or_mips = 0;

static uint32_t read_be32(const uint8_t *p) {
    return ((uint32_t)p[0] << 24) |
           ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8)  |
           ((uint32_t)p[3]);
}

static int is_ddx(const char *filename) {
    size_t len = strlen(filename);
    return (len >= 4 && strcasecmp(filename + len - 4, ".ddx") == 0);
}

static uint8_t calc_expected_b04(uint32_t max_dim) {
    if (max_dim < 128) return 0;
    uint8_t k = 1;
    uint32_t a = 128;
    while (a < max_dim) {
        k++;
        a *= 2;
    }
    return k;
}

static void check_ddx_file(const char *filepath) {
    FILE *f = fopen(filepath, "rb");
    if (!f) {
        printf("[OPEN ERROR] %s\n", filepath);
        return;
    }

    uint8_t hdr[148];
    size_t n = fread(hdr, 1, sizeof(hdr), f);
    fclose(f);

    if (n < sizeof(hdr)) {
        printf("[BROKEN < 148B] %s\n", filepath);
        return;
    }

    // Проверка сигнатуры 33 50 5A 4F ("3PZO")
    if (hdr[0] != 0x33 || hdr[1] != 0x50 || hdr[2] != 0x5A || hdr[3] != 0x4F) {
        printf("[NOT DDX] %s (magic: %02X %02X %02X %02X)\n",
               filepath, hdr[0], hdr[1], hdr[2], hdr[3]);
        return;
    }

    total_files++;

    uint32_t height    = read_be32(&hdr[0x14]);
    uint32_t width     = read_be32(&hdr[0x18]);
    uint32_t mip_count = read_be32(&hdr[0x24]);
    uint32_t max_dim   = (width > height) ? width : height;
    uint32_t min_dim   = (width < height) ? width : height;

    // 1. Проверка размера (не 1024x1024)
    if (width != 1024 || height != 1024) {
        non_1024_count++;
        printf("[SIZE != 1024x1024] %s -> %ux%u\n", filepath, width, height);
    }

    // 2. Проверка на прямоугольные текстуры (ширина != высоте)
    if (width != height) {
        rect_count++;
        printf("[RECT W != H] %s -> %ux%u\n", filepath, width, height);
    }

    // 3. Проверка байтов A8R8G8B8 / X8R8G8B8 (смещения 0x60..0x73: BitCount + R/G/B/A маски)
    uint32_t pf_flags = read_be32(&hdr[0x58]);
    uint32_t fourcc   = read_be32(&hdr[0x5C]);
    uint32_t bits     = read_be32(&hdr[0x60]);
    uint32_t r_mask   = read_be32(&hdr[0x64]);
    uint32_t g_mask   = read_be32(&hdr[0x68]);
    uint32_t b_mask   = read_be32(&hdr[0x6C]);
    uint32_t a_mask   = read_be32(&hdr[0x70]);

    if (fourcc == 0 || bits != 0 || r_mask != 0 || g_mask != 0 || b_mask != 0 || a_mask != 0) {
        rgba_count++;
        printf("[RGBA/NON-DXT] %s -> flags=0x%08X fourcc=0x%08X bits=%u R=0x%08X G=0x%08X B=0x%08X A=0x%08X\n",
               filepath, pf_flags, fourcc, bits, r_mask, g_mask, b_mask, a_mask);
    }

    // 4. Подсчёт уровней по слотам длин (0x88 = small, 0x8C = medium, 0x90 = large)
    uint32_t len_small  = read_be32(&hdr[0x88]);
    uint32_t len_medium = read_be32(&hdr[0x8C]);
    uint32_t len_large  = read_be32(&hdr[0x90]);

    int levels = (len_small > 0 ? 1 : 0) + (len_medium > 0 ? 1 : 0) + (len_large > 0 ? 1 : 0);

    // 5. Проверка байта 0x04 по всей базе
    uint8_t actual_b04   = hdr[0x04];
    uint8_t expected_b04 = calc_expected_b04(max_dim);
    if (actual_b04 != expected_b04) {
        byte04_mismatch++;
        printf("[BYTE 0x04 MISMATCH] %s (%ux%u, mips=%u, lvl=%d) -> got 0x%02X, exp 0x%02X\n",
               filepath, width, height, mip_count, levels, actual_b04, expected_b04);
    }

    // Сценарий: уровней ровно 3
    if (levels == 3) {
        lvl3_total++;

        if (width != 1024 || height != 1024) {
            lvl3_non_1024++;
            printf("[LVL3 SIZE != 1024x1024] %s -> %ux%u\n", filepath, width, height);
        }

        double ratio_med   = (double)len_medium / (double)len_large;
        double ratio_small = (double)len_small  / (double)len_large;

        if (ratio_med < 0.245 || ratio_med > 0.270 || ratio_small < 0.075 || ratio_small > 0.090) {
            lvl3_ratio_mismatch++;
            printf("[LVL3 RATIO OUT OF RANGE] %s (%ux%u) -> med=%.4f (%.2f%%), small=%.4f (%.2f%%) [S=%u, M=%u, L=%u]\n",
                   filepath, width, height,
                   ratio_med, ratio_med * 100.0,
                   ratio_small, ratio_small * 100.0,
                   len_small, len_medium, len_large);
        }
    }

    // Сценарий: уровней ровно 2
    if (levels == 2) {
        lvl2_total++;

        if (len_small == 0 || len_medium == 0 || len_large != 0) {
            lvl2_bad_slots++;
            printf("[LVL2 UNEXPECTED SLOTS] %s (%ux%u) -> [S=%u, M=%u, L=%u]\n",
                   filepath, width, height, len_small, len_medium, len_large);
        }
    }

    // Сценарий: уровень ровно 1 (ожидаем запись строго в medium, 0x8C, и max_dim < 128 или mips == 1)
    if (levels == 1) {
        lvl1_total++;

        if (len_small != 0 || len_medium == 0 || len_large != 0) {
            lvl1_bad_slots++;
            printf("[LVL1 UNEXPECTED SLOTS] %s (%ux%u) -> [S=%u, M=%u, L=%u]\n",
                   filepath, width, height, len_small, len_medium, len_large);
        }

        if (!(min_dim < 128 || mip_count <= 1)) {
            lvl1_big_or_mips++;
            printf("[LVL1 >=128 & MIPS>1] %s (%ux%u, mips=%u, b04=0x%02X) -> [S=%u, M=%u, L=%u]\n",
                   filepath, width, height, mip_count, actual_b04, len_small, len_medium, len_large);
        }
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
            } else if (S_ISREG(st.st_mode) && is_ddx(entry->d_name)) {
                check_ddx_file(full_path);
            }
        }
    }
    closedir(dir);
}

int main(int argc, char **argv) {
    const char *start_dir = (argc > 1) ? argv[1] : ".";
    scan_dir(start_dir);

    printf("----------------------------------------------------------------------\n");
    printf("Total .ddx scanned:          %llu\n", (unsigned long long)total_files);
    printf("Not 1024x1024:               %llu\n", (unsigned long long)non_1024_count);
    printf("Rectangle-like resolution:   %llu\n", (unsigned long long)rect_count);
    printf("RGBA / Non-DXT:              %llu\n", (unsigned long long)rgba_count);
    printf("Byte 0x04 mismatches:        %llu\n", (unsigned long long)byte04_mismatch);
    printf("3-level .ddx total:          %llu\n", (unsigned long long)lvl3_total);
    printf("3-level != 1024x1024:        %llu\n", (unsigned long long)lvl3_non_1024);
    printf("3-level ratio mismatch:      %llu\n", (unsigned long long)lvl3_ratio_mismatch);
    printf("2-level .ddx total:          %llu\n", (unsigned long long)lvl2_total);
    printf("2-level bad slot combo:      %llu\n", (unsigned long long)lvl2_bad_slots);
    printf("1-level .ddx total:          %llu\n", (unsigned long long)lvl1_total);
    printf("1-level bad slot combo:      %llu\n", (unsigned long long)lvl1_bad_slots);
    printf("1-level >=128 & mips>1:      %llu\n", (unsigned long long)lvl1_big_or_mips);
    return 0;
}
