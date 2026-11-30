"""
src/detectors/iqr.py
====================
Interquartile Range (IQR) anomaly detector for univariate time series with
robust degenerate-spread handling and nearest-fence severity scoring.

IQR Method
----------
The IQR is the spread of the middle 50% of the distribution:

    IQR = Q3 - Q1     (Q1 = 25th percentile, Q3 = 75th percentile)

Outlier fences are constructed using a *multiplier* (default 2.0):

    lower_fence = Q1 - multiplier * IQR
    upper_fence = Q3 + multiplier * IQR

Any observation outside [lower_fence, upper_fence] is flagged.

Multiplier Choice
-----------------
The classical Tukey (1977) fence uses multiplier = 1.5. For macroeconomic
data with heavy tails and occasional regime changes, 1.5 produces excessive
false positives. A multiplier of 2.0 is used here as a conservative setting
that flags only materially extreme values.

Degenerate-Spread Policy
------------------------
When series contain repeated or discrete values, >50% of observations may be
identical, causing Q1 == Q3 and IQR == 0:
1. Entirely Constant Series: When range (max - min) <= 1e-12, all observations
   are identical. The series has zero dispersion and zero deviations; it returns
   an empty anomaly list ([]).
2. Degenerate Spread with Deviations: When IQR <= 1e-12 but range > 1e-12 (e.g.
   19 zeros and one 100), standard IQR collapses. The detector falls back to
   the Mean Absolute Deviation from the median (MAD_mean = mean(|x - median|)),
   or sample standard deviation if MAD_mean <= 1e-12. This provides a strictly
   positive, finite, and robust scale estimator to construct effective fences
   and compute finite severity scores without silent data dropping.

Severity Scoring (Nearest Violated Fence)
-----------------------------------------
Severity is evaluated strictly using the breached (violated) fence:

    excess = val - upper_fence   (if val > upper_fence)
    excess = lower_fence - val   (if val < lower_fence)
    score  = excess / scale      (where scale = IQR or fallback MAD)

Classification:
  - low    : score <= 1.5
  - medium : 1.5 < score <= 3.0
  - high   : score > 3.0

Robust Input Handling
---------------------
Missing values (NaN, None) and non-finite values (inf, -inf) are dropped prior
to quartile estimation. If fewer than 4 valid observations remain, an empty
list is returned due to insufficient sample size.
"""

import numpy as np
import pandas as pd


def detect_iqr(
    series: pd.Series,
    multiplier: float = 2.0,
) -> list[dict]:
    """Flag observations outside the IQR-based outlier fences.

    Parameters
    ----------
    series : pd.Series
        Date-indexed numeric series. Missing or non-finite values are filtered.
    multiplier : float, default=2.0
        Fence width expressed as multiples of the dispersion scale.

    Returns
    -------
    list[dict]
        Each dict contains keys: ``date``, ``value``, ``type`` (``"iqr"``),
        ``score``, ``severity``, ``description``.
    """
    # 1. Clean input: drop missing and non-finite entries
    clean = pd.to_numeric(series, errors="coerce").dropna()
    clean = clean[np.isfinite(clean)]

    # 2. Insufficient sample size check (< 4 observations cannot define 4 quantiles)
    if len(clean) < 4:
        return []

    # 3. Check for entirely constant data
    val_min = float(clean.min())
    val_max = float(clean.max())
    spread_range = val_max - val_min
    if spread_range <= 1e-12:
        return []

    # 4. Compute quartiles and evaluate degenerate-spread policy
    q1 = float(clean.quantile(0.25))
    q3 = float(clean.quantile(0.75))
    iqr = q3 - q1

    if iqr > 1e-12 and not np.isnan(iqr):
        scale = iqr
        is_fallback = False
    else:
        # Zero-IQR degenerate spread with deviations: fallback to Mean Absolute Deviation from median
        median = float(clean.median())
        mad_mean = float((clean - median).abs().mean())
        if mad_mean > 1e-12 and not np.isnan(mad_mean):
            scale = mad_mean
        else:
            scale = float(clean.std(ddof=1))
        is_fallback = True

    # 5. Outlier fences
    lower = q1 - multiplier * scale
    upper = q3 + multiplier * scale

    anomalies: list[dict] = []

    for date, val in clean.items():
        val_f = float(val)
        if val_f > upper:
            excess = val_f - upper
            direction = "above"
        elif val_f < lower:
            excess = lower - val_f
            direction = "below"
        else:
            continue

        dist = excess / scale
        severity = "high" if dist > 3.0 else "medium" if dist > 1.5 else "low"
        date_str = date.strftime("%Y-%m-%d") if hasattr(date, "strftime") else str(date)

        fallback_note = " (zero-IQR fallback to MAD)" if is_fallback else ""
        desc = (
            f"IQR outlier{fallback_note} — {direction} expected range "
            f"[{lower:.2f}, {upper:.2f}]"
        )

        anomalies.append({
            "date": date_str,
            "value": round(val_f, 4),
            "type": "iqr",
            "score": round(float(dist), 3),
            "severity": severity,
            "description": desc,
        })

    return anomalies
