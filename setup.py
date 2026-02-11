from setuptools import setup, find_packages

setup(
    name="aur-manager",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "textual",
        "requests",
        "rich",
    ],
    entry_points={
        "console_scripts": [
            "aur-manager=aur_manager.ui:main",
        ],
    },
    author="haminatorr/antigravity",
    description="A TUI for managing AUR packages",
    keywords="aur arch linux tui",
    python_requires=">=3.8",
)
