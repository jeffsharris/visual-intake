from setuptools import find_packages, setup

setup(
    name="visual-intake",
    version="0.1.0",
    description="Reusable PDF/image intake for OpenAI Responses API workflows.",
    packages=find_packages("src"),
    package_dir={"": "src"},
    python_requires=">=3.9",
    entry_points={
        "console_scripts": [
            "visual-intake=visual_intake.cli:main",
        ]
    },
)
