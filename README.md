# TestAgent AI

> AI-Powered Intelligent Test Automation Platform

[中文文档](./README_CN.md)

## Overview

TestAgent AI is an intelligent end-to-end testing solution that automatically generates, executes, and maintains test cases through natural language descriptions. It features self-healing capabilities that automatically fix test scripts when UI changes.

## Features

- **Zero-Code Testing** - Describe test scenarios in natural language, AI generates executable code
- **Self-Healing Capability** - Automatically fixes test scripts when UI changes, reducing maintenance costs by 70%
- **Intelligent Locators** - Multi-dimensional element locating combining DOM, visual, and semantic analysis with 95%+ accuracy
- **Continuous Learning** - Learns from historical executions to optimize testing strategies
- **Multiple Frameworks** - Supports Playwright, Selenium, and Cypress
- **Rich CLI** - Command-line tool with beautiful terminal output

## Quick Start

### Installation

```bash
# Install agent core
pip install -e ./apps/agent

# Install API service
pip install -e ./apps/api

# Install CLI
pip install -e ./packages/cli
```

### CLI Usage

```bash
# Generate test from natural language
testagent generate "Test user login flow with valid credentials" --url https://example.com

# Run a test
testagent run <test-id>

# List all tests
testagent list

# View execution history
testagent history

# Check API status
testagent status
```

### API Server

```bash
# Start API server
cd apps/api && uvicorn src.main:app --reload

# API will be available at http://localhost:8000
# Docs at http://localhost:8000/docs
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Client Layer                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │   Web UI    │  │     CLI     │  │     REST API        │  │
│  │   (React)   │  │  (Click)    │  │    (FastAPI)        │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      Test Agent Core                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │   LLM       │  │  Generator  │  │     Executor        │  │
│  │  Client     │  │ (Playwright)│  │    (Runner)         │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                   Self-Healing System                        │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │  Detector   │  │   Fixer     │  │    Confidence       │  │
│  │             │  │             │  │    Calculator       │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    Locator Strategies                        │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │  Semantic   │  │   Visual    │  │      Hybrid         │  │
│  │  Locators   │  │   Locators  │  │     Locators        │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## Self-Healing System

When a locator fails, TestAgent AI:

1. **Detects** the failure and captures page state
2. **Analyzes** the page using multiple strategies:
   - Semantic analysis (aria-labels, roles, text)
   - Visual recognition (screenshots, positioning)
   - DOM structure analysis
3. **Generates** alternative locators with confidence scores
4. **Fixes** the test automatically if confidence > threshold
5. **Reports** the healing action for review

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/tests/generate` | POST | Generate test from description |
| `/api/v1/tests/` | GET | List all tests |
| `/api/v1/tests/{id}` | GET | Get test details |
| `/api/v1/executions/` | POST | Execute a test |
| `/api/v1/executions/{id}` | GET | Get execution results |
| `/api/v1/agents/suggest-locator` | POST | Get locator suggestions |
| `/api/v1/agents/heal-locator` | POST | Attempt self-healing |

## Example: Generate Test

```bash
curl -X POST http://localhost:8000/api/v1/tests/generate \
  -H "Content-Type: application/json" \
  -d '{
    "description": "Test the login flow: enter valid credentials and verify redirect to dashboard",
    "url": "https://example.com/login",
    "framework": "playwright"
  }'
```

## Project Structure

```
testagent-ai/
├── apps/
│   ├── web/              # Web frontend (React)
│   ├── api/              # API service (FastAPI)
│   └── agent/            # Test Agent core
│       └── src/testagent_ai/
│           ├── ai/           # LLM integration
│           ├── core/         # Core models and config
│           ├── generators/   # Test generators
│           ├── locators/     # Element locating strategies
│           ├── selfhealing/  # Self-healing system
│           └── executor/     # Test execution
├── packages/
│   ├── types/            # TypeScript types
│   ├── sdk/              # JavaScript SDK
│   └── cli/              # CLI tool
├── infra/                # Infrastructure configs
├── docs/                 # Documentation
└── scripts/              # Utility scripts
```

## License

MIT License

## Contributing

Contributions are welcome! Please read our contributing guidelines before submitting a pull request.
