import numpy as np


def calculate_mape(actual, predicted):
    actual = np.array(actual)
    predicted = np.array(predicted)

    mask = actual != 0
    actual = actual[mask]
    predicted = predicted[mask]

    if len(actual) == 0:
        return None

    return round(np.mean(np.abs((actual - predicted) / actual)) * 100, 2)
