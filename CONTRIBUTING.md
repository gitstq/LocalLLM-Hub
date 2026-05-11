# Contributing to LocalLLM Hub

Thank you for your interest in contributing to LocalLLM Hub! This document provides guidelines for contributing.

## Development Setup

1. Fork the repository
2. Clone your fork: `git clone https://github.com/YOUR_USERNAME/LocalLLM-Hub.git`
3. Install dependencies: `pip install -e ".[dev]"`
4. Run tests: `python -m pytest tests/ -v`

## Code Style

- Follow PEP 8 conventions
- Use type hints where possible
- Add docstrings to all public functions and classes
- Keep functions focused and small

## Commit Messages

Follow the Angular convention:

- `feat:` New feature
- `fix:` Bug fix
- `docs:` Documentation update
- `refactor:` Code refactoring
- `test:` Test-related changes
- `chore:` Build/tooling changes
- `perf:` Performance improvement

## Pull Request Process

1. Create a feature branch from `main`
2. Make your changes with tests
3. Ensure all tests pass
4. Update documentation if needed
5. Submit your PR with a clear description

## Reporting Issues

When reporting issues, please include:
- OS and Python version
- Steps to reproduce
- Expected vs actual behavior
- Relevant logs

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
