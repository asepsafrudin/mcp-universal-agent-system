//! # MCP Execution Engine
//!
//! A [Model Context Protocol](https://modelcontextprotocol.io) server that
//! validates and executes JavaScript/TypeScript and Python snippets inside a
//! sandboxed workspace.
//!
//! The crate is split into three layers with one-way dependencies:
//!
//! - [`protocol`] — JSON-RPC 2.0 envelope + MCP semantics. Transport-agnostic:
//!   nothing in here knows that stdin/stdout exist.
//! - [`sandbox`] — process isolation, timeouts and temporary-workspace
//!   lifecycle for code execution (implemented in Phase 2).
//! - [`validators`] — tree-sitter syntax checks that run before any execution
//!   (Phase 3).
//!
//! `main.rs` is a thin binary: it parses CLI flags, wires the modules together
//! and pumps newline-delimited JSON through the protocol handler. Keeping the
//! core in a library makes the protocol testable without spawning a process.

pub mod error;
pub mod protocol;
pub mod sandbox;
pub mod validators;
