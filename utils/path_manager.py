from pathlib import Path

class PathManager:
    _instance = None
    _base_dir = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(PathManager, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if self._base_dir is None:
            # Get the project root directory (where pyproject.toml is located)
            self._base_dir = self._find_project_root()

    @staticmethod
    def _find_project_root() -> Path:
        """Find the project root directory by looking for pyproject.toml"""
        current = Path.cwd()
        while current != current.parent:
            if (current / "pyproject.toml").exists():
                return current
            current = current.parent
        raise RuntimeError("Could not find project root directory (pyproject.toml)")

    @property
    def base_dir(self) -> Path:
        """Get the project root directory"""
        return self._base_dir

    def get_path(self, *path_parts: str) -> Path:
        """Get a path relative to the project root"""
        return self.base_dir.joinpath(*path_parts)

    def get_email_automation_path(self, *path_parts: str) -> Path:
        """Get a path relative to the email_automation directory"""
        return self.get_path("email_automation", *path_parts)

    def get_social_media_path(self, *path_parts: str) -> Path:
        """Get a path relative to the social_media_automation directory"""
        return self.get_path("social_media_automation", *path_parts)

    def get_pages_path(self, *path_parts: str) -> Path:
        """Get a path relative to the pages directory"""
        return self.get_path("pages", *path_parts)

def get_file_stem(file_path: str) -> str:
    """Return the stem (filename without extension) from a file path."""
    return Path(file_path).stem if file_path else ""

# Create a singleton instance
path_manager = PathManager() 