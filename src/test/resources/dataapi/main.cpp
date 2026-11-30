#include <cstring>

int positive_value(int value);
int negative_value(int value);
int zero_value(int value);
int both_positive(int x, int y);

int main(int argc, char **argv)
{
    if (argc != 2) {
        return 2;
    }
    if (std::strcmp(argv[1], "positive") == 0) {
        (void)positive_value(5);
        return 0;
    }
    if (std::strcmp(argv[1], "positive-zero") == 0) {
        (void)positive_value(0);
        return 0;
    }
    if (std::strcmp(argv[1], "negative") == 0) {
        (void)negative_value(-5);
        return 0;
    }
    if (std::strcmp(argv[1], "negative-zero") == 0) {
        (void)negative_value(0);
        return 0;
    }
    if (std::strcmp(argv[1], "zero") == 0) {
        (void)zero_value(0);
        return 0;
    }
    if (std::strcmp(argv[1], "zero-nonzero") == 0) {
        (void)zero_value(1);
        return 0;
    }
    if (std::strcmp(argv[1], "both-positive") == 0) {
        (void)both_positive(1, 1);
        return 0;
    }
    if (std::strcmp(argv[1], "x-negative") == 0) {
        (void)both_positive(-1, 1);
        return 0;
    }
    if (std::strcmp(argv[1], "y-negative") == 0) {
        (void)both_positive(1, -1);
        return 0;
    }
    return 3;
}
