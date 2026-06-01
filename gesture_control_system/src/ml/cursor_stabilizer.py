import math

def smoothing_factor(t_e, cutoff):
    r = 2 * math.pi * cutoff * t_e
    return r / (r + 1)

def exponential_smoothing(a, x, x_prev):
    return a * x + (1 - a) * x_prev

class OneEuroFilter:
    """
    1 Euro Filter implementation for cursor stabilization.
    Effectively removes high-frequency jitter at low speeds (min_cutoff) 
    and reduces lag at high speeds (beta).
    """
    def __init__(self, min_cutoff=1.0, beta=0.0, d_cutoff=1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self.x_prev = None
        self.dx_prev = 0.0
        self.t_prev = None

    def __call__(self, t, x):
        if self.x_prev is None:
            self.x_prev = x
            self.dx_prev = 0.0
            self.t_prev = t
            return x

        t_e = t - self.t_prev
        if t_e <= 0:
            return x
            
        # The noisy derivative
        dx = (x - self.x_prev) / t_e
        
        # Exponential smoothing of derivative
        a_d = smoothing_factor(t_e, self.d_cutoff)
        dx_hat = exponential_smoothing(a_d, dx, self.dx_prev)
        
        # Dynamic Cutoff frequency
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        
        # Exponential smoothing of the signal
        a = smoothing_factor(t_e, cutoff)
        x_hat = exponential_smoothing(a, x, self.x_prev)
        
        self.x_prev = x_hat
        self.dx_prev = dx_hat
        self.t_prev = t
        
        return x_hat

class VelocityAdaptiveSmoother:
    """
    Interpolates smoothing factor (alpha) based on current velocity.
    Provides heavy smoothing at low speeds and light smoothing at high speeds.
    """
    def __init__(self, config=None):
        if config is None:
            config = {}
        self.x_prev = None
        self.y_prev = None
        self.update_config(config)

    def update_config(self, config):
        motion = config.get('motion', {})
        self.alpha_low = motion.get('smoothing_low_v', 0.10)
        self.alpha_high = motion.get('smoothing_high_v', 0.85)
        v_range = motion.get('velocity_range', [0.005, 0.08])
        self.v_min = v_range[0]
        self.v_max = v_range[1]

    def __call__(self, x, y, velocity):
        if self.x_prev is None or self.y_prev is None:
            self.x_prev = x
            self.y_prev = y
            return x, y, self.alpha_high

        # Calculate dynamic alpha based on velocity
        if velocity <= self.v_min:
            alpha = self.alpha_low
        elif velocity >= self.v_max:
            alpha = self.alpha_high
        else:
            # Linear interpolation
            t = (velocity - self.v_min) / (self.v_max - self.v_min)
            alpha = self.alpha_low + t * (self.alpha_high - self.alpha_low)

        x_hat = alpha * x + (1 - alpha) * self.x_prev
        y_hat = alpha * y + (1 - alpha) * self.y_prev

        self.x_prev = x_hat
        self.y_prev = y_hat

        return x_hat, y_hat, alpha
