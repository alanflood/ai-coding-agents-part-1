from stats import mean, median


def summarise(times):
    return {"runs": len(times), "mean": mean(times), "median": median(times)}
