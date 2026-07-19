# Patshala AI — Prompt Templates

This directory contains all LLM prompt templates used by the AI services.

## Files

- `course_generation.py` — System + user prompts for generating course structure from PDF content
- (Future) `quiz_generation.py` — Prompts for generating quizzes
- (Future) `chat.py` — Prompts for RAG-based chat

## Design Principles

1. **Structured Output**: All prompts request JSON-only responses with explicit schemas
2. **Role Clarity**: System prompts define the AI's role and constraints
3. **Few-Shot Examples**: Include examples where output structure is complex
4. **Guard Rails**: Explicit instructions to avoid hallucination and stay grounded in source material
