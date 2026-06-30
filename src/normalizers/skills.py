"""Canonical skill name mapping."""
from __future__ import annotations

# Map of lowercase variants → canonical name
_SKILL_CANON: dict[str, str] = {
    # Languages
    "python": "Python", "python3": "Python", "py": "Python",
    "javascript": "JavaScript", "js": "JavaScript", "ecmascript": "JavaScript",
    "typescript": "TypeScript", "ts": "TypeScript",
    "java": "Java",
    "c++": "C++", "cpp": "C++",
    "c#": "C#", "csharp": "C#",
    "go": "Go", "golang": "Go",
    "rust": "Rust",
    "ruby": "Ruby",
    "php": "PHP",
    "scala": "Scala",
    "kotlin": "Kotlin",
    "swift": "Swift",
    "r": "R",
    "sql": "SQL",
    # Frameworks / libraries
    "react": "React", "reactjs": "React", "react.js": "React",
    "angular": "Angular", "angularjs": "Angular",
    "vue": "Vue.js", "vuejs": "Vue.js", "vue.js": "Vue.js",
    "node": "Node.js", "nodejs": "Node.js", "node.js": "Node.js",
    "django": "Django",
    "flask": "Flask",
    "fastapi": "FastAPI",
    "spring": "Spring", "spring boot": "Spring Boot",
    "rails": "Ruby on Rails", "ruby on rails": "Ruby on Rails",
    # Cloud / infra
    "aws": "AWS", "amazon web services": "AWS",
    "gcp": "GCP", "google cloud": "GCP",
    "azure": "Azure",
    "docker": "Docker",
    "kubernetes": "Kubernetes", "k8s": "Kubernetes",
    "terraform": "Terraform",
    # Data / ML
    "machine learning": "Machine Learning", "ml": "Machine Learning",
    "deep learning": "Deep Learning", "dl": "Deep Learning",
    "tensorflow": "TensorFlow",
    "pytorch": "PyTorch",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "spark": "Apache Spark", "apache spark": "Apache Spark",
    # Tools
    "git": "Git",
    "linux": "Linux",
    "redis": "Redis",
    "postgresql": "PostgreSQL", "postgres": "PostgreSQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "graphql": "GraphQL",
    "rest api": "REST APIs", "rest": "REST APIs",
}


def canonicalize_skill(raw: str) -> str:
    """Return canonical skill name; fall back to title-cased original."""
    if not raw:
        return raw
    key = raw.strip().lower()
    return _SKILL_CANON.get(key, raw.strip().title())
