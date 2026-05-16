"""Setup script for Clinical-Pathway-Gamified-Handoff."""
from setuptools import setup, find_packages

with open("requirements.txt") as f:
    requirements = f.read().splitlines()

setup(
    name="clinical-pathway-gamified-handoff",
    version="0.1.0",
    description="Clinical pathway execution gamified handoff system",
    author="",
    author_email="",
    url="",
    packages=find_packages(),
    install_requires=requirements,
    entry_points={
        "console_scripts": [
            "pathway-cli=cli.cli:cli",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Healthcare Industry",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
    python_requires=">=3.8",
)