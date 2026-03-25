# TestAgent AI

> AI-Powered Intelligent Test Automation Agent

## Overview

TestAgent AI is an intelligent end-to-end testing solution that automatically generates, executes, and maintains test cases through natural language descriptions.

## Features

- **Zero-Code Testing**: Describe test scenarios in natural language, AI generates executable code
- **Self-Healing Capability**: Automatically fixes test scripts when UI changes, reducing maintenance costs by 70%
- **Intelligent Locators**: Multi-dimensional element locating combining DOM, visual, and semantic analysis with 95%+ accuracy
- **Continuous Learning**: Learns from historical executions to optimize testing strategies

## Quick Start

```bash
# Install dependencies
pip install -e ./apps/agent
pip install -e ./apps/api

# Run the API server
cd apps/api && uvicorn src.main:app --reload

# Run CLI
testagent generate "Test user login flow" --url https://example.com
```

## Project Structure

```
testagent-ai/
├── apps/
│   ├── web/          # Web frontend (React)
│   ├── api/          # API service (FastAPI)
│   └── agent/        # Test Agent core
├── packages/
│   ├── types/        # TypeScript types
│   ├── sdk/          # JavaScript SDK
│   └── cli/          # CLI tool
├── infra/            # Infrastructure configs
├── docs/             # Documentation
└── scripts/          # Utility scripts
```

## Documentation

- [Architecture Guide](docs/architecture/README.md)
- [API Reference](docs/api/README.md)
- [User Guide](docs/guides/README.md)

## License

MIT License
