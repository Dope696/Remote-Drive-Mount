from setuptools import setup, find_packages

setup(
    name="remote-drive-mount",
    version="1.0.0",
    description="Mount SFTP/FTP connections as Windows drives",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    license="MIT",
    packages=find_packages(),
    python_requires=">=3.8",
    entry_points={
        "gui_scripts": [
            "remote-drive-mount = main:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Environment :: GUI :: Win32 (MS Windows)",
        "Intended Audience :: End Users/Desktop",
        "License :: OSI Approved :: MIT License",
        "Operating System :: Microsoft :: Windows",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: System :: Filesystems",
    ],
)
