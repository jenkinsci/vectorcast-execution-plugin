int positive_value(int value)
{
    if (value > 0) {
        return value;
    }
    return 0;
}

int negative_value(int value)
{
    if (value < 0) {
        return -value;
    }
    return 0;
}

int both_positive(int x, int y)
{
    if (x > 0 && y > 0) {
        return 1;
    }
    return 0;
}
