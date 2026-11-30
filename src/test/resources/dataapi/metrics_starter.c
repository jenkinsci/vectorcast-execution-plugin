int isPositive(int x);
int isNegative(int x);

static int isPositiveImp(int x)
{
    if (x <= 0) {
        return 0;
    }
    return 1;
}

static int isNegativeImp(int x)
{
    if (x >= 0) {
        return 0;
    }
    return 1;
}

int isPositive(int x)
{
    return isPositiveImp(x);
}

int isNegative(int x)
{
    return isNegativeImp(x);
}
