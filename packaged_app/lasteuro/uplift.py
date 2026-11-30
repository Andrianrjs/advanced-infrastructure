"""Uplift model: one model on customers who got a coupon, one on customers who did not."""
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier


def _model():
    return GradientBoostingClassifier(
        n_estimators=150, max_depth=3, learning_rate=0.05, min_samples_leaf=40, random_state=0
    )


class TwoModelUplift:
    def fit(self, X, treated, stayed):
        t = np.asarray(treated) == 1
        y = np.asarray(stayed)
        self.with_coupon = _model().fit(X[t], y[t])
        self.without_coupon = _model().fit(X[~t], y[~t])
        return self

    def predict(self, X):
        """Extra chance of staying if the customer gets the coupon."""
        return self.with_coupon.predict_proba(X)[:, 1] - self.without_coupon.predict_proba(X)[:, 1]


def qini_curve(score, treated, stayed):
    """Extra customers kept as we go down the ranking, read from observed outcomes."""
    order = np.argsort(-score)
    t, y = treated[order], stayed[order]
    n_t, n_c = np.cumsum(t), np.cumsum(1 - t)
    y_t, y_c = np.cumsum(y * t), np.cumsum(y * (1 - t))
    with np.errstate(divide="ignore", invalid="ignore"):
        q = y_t - np.where(n_c > 0, y_c * n_t / n_c, 0.0)
    return np.concatenate([[0.0], q])


def qini_coefficient(score, treated, stayed):
    """Average gap between the model's curve and a random ranking: above 0 means better than random."""
    q = qini_curve(score, treated, stayed)
    return float(np.mean(q - np.linspace(0, q[-1], len(q))))
