from typing import List, Tuple


def moving_average(history: List[float], window: int = 3) -> List[float]:
    if window < 1 or len(history) < window:
        return []
    averages = []
    for i in range(window, len(history) + 1):
        window_slice = history[i - window : i]
        averages.append(sum(window_slice) / len(window_slice))
    return averages


def exponential_smoothing(history: List[float], alpha: float = 0.3) -> List[float]:
    if not history or not (0.0 < alpha <= 1.0):
        return []
    forecast = history[0]
    output = []
    for actual in history[1:]:
        forecast = alpha * actual + (1 - alpha) * forecast
        output.append(forecast)
    return output


def forecast_next(history: List[float], method: str = 'moving_average', **kwargs) -> float:
    if not history:
        return 0.0
    if method == 'moving_average':
        window = kwargs.get('window', min(3, len(history)))
        if len(history) < window:
            return sum(history) / len(history)
        return sum(history[-window:]) / window
    if method == 'exponential_smoothing':
        alpha = kwargs.get('alpha', 0.3)
        forecast = history[0]
        for actual in history[1:]:
            forecast = alpha * actual + (1 - alpha) * forecast
        return forecast
    return history[-1]


def forecast_demand(history: List[float], periods: int = 1, method: str = 'moving_average', **kwargs) -> List[float]:
    forecasts = []
    values = history.copy()
    for _ in range(periods):
        next_value = forecast_next(values, method=method, **kwargs)
        forecasts.append(next_value)
        values.append(next_value)
    return forecasts
