import pygetwindow as gw
import time

class ContextManager:
    """
    Detects the active OS window and determines the interaction profile.
    Uses caching to avoid calling OS APIs every frame.
    """
    def __init__(self):
        self.browser_keywords = ["chrome", "edge", "firefox", "brave"]
        self.media_keywords = ["spotify", "vlc", "media player", "youtube"]
        self.presentation_keywords = ["powerpoint", "keynote", "google slides"]
        self.ide_keywords = ["code", "vscode", "pycharm", "intellij", "studio"]
        self.file_manager_keywords = ["explorer", "finder"]
        
        self.cache_ttl = 0.5  # seconds
        self.last_check_time = 0
        self.cached_mode = "global"
        
    def get_active_mode(self):
        now = time.time()
        if now - self.last_check_time < self.cache_ttl:
            return self.cached_mode
            
        try:
            active_window = gw.getActiveWindow()
            if active_window is None:
                self.cached_mode = "global"
            else:
                title = active_window.title.lower()
                
                if any(k in title for k in self.browser_keywords):
                    self.cached_mode = "browser"
                elif any(k in title for k in self.media_keywords):
                    self.cached_mode = "media"
                elif any(k in title for k in self.presentation_keywords):
                    self.cached_mode = "presentation"
                elif any(k in title for k in self.ide_keywords):
                    self.cached_mode = "ide"
                elif any(k in title for k in self.file_manager_keywords):
                    self.cached_mode = "file_manager"
                else:
                    self.cached_mode = "global"
        except Exception:
            self.cached_mode = "global"
            
        self.last_check_time = now
        return self.cached_mode
