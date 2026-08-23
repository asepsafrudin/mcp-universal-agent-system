import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";
import Redis from "ioredis";

// Inisialisasi koneksi Redis
const redis = new Redis({
  host: process.env.REDIS_HOST || "127.0.0.1",
  port: parseInt(process.env.REDIS_PORT || "6379", 10),
});

// Setup server MCP
const server = new McpServer({
  name: "redis-stm-server",
  version: "1.0.0",
});

// Tool: SET
server.tool(
  "set_key",
  "Set a key in Redis (Short Term Memory). Always use TTL for ephemeral data.",
  {
    key: z.string().describe("Key to set, format: {namespace}:{session_id}:*"),
    value: z.string().describe("Value to store"),
    ttl: z.number().optional().describe("Time to live in seconds (TTL)"),
  },
  async ({ key, value, ttl }) => {
    try {
      if (ttl) {
        await redis.setex(key, ttl, value);
        return { content: [{ type: "text", text: `OK - Key '${key}' set with TTL ${ttl}s` }] };
      } else {
        await redis.set(key, value);
        return { content: [{ type: "text", text: `OK - Key '${key}' set without TTL (WARNING: STM should use TTL)` }] };
      }
    } catch (e) {
      return { content: [{ type: "text", text: `Error: ${e.message}` }], isError: true };
    }
  }
);

// Tool: GET
server.tool(
  "get_key",
  "Get a value from Redis",
  {
    key: z.string().describe("Key to retrieve"),
  },
  async ({ key }) => {
    try {
      const value = await redis.get(key);
      if (value === null) {
        return { content: [{ type: "text", text: `Not found: Key '${key}' does not exist or has expired.` }] };
      }
      return { content: [{ type: "text", text: value }] };
    } catch (e) {
      return { content: [{ type: "text", text: `Error: ${e.message}` }], isError: true };
    }
  }
);

// Tool: EXPIRE
server.tool(
  "expire_key",
  "Set a timeout on a key",
  {
    key: z.string().describe("Key to set TTL"),
    ttl: z.number().describe("Time to live in seconds"),
  },
  async ({ key, ttl }) => {
    try {
      const result = await redis.expire(key, ttl);
      return { content: [{ type: "text", text: result ? `OK - TTL set to ${ttl}s for '${key}'` : `Failed - Key '${key}' not found` }] };
    } catch (e) {
      return { content: [{ type: "text", text: `Error: ${e.message}` }], isError: true };
    }
  }
);

// Tool: PUBLISH
server.tool(
  "publish_message",
  "Publish a message to a Redis channel",
  {
    channel: z.string().describe("Channel to publish to"),
    message: z.string().describe("Message payload"),
  },
  async ({ channel, message }) => {
    try {
      const clientsReceived = await redis.publish(channel, message);
      return { content: [{ type: "text", text: `OK - Message published to '${channel}', received by ${clientsReceived} clients` }] };
    } catch (e) {
      return { content: [{ type: "text", text: `Error: ${e.message}` }], isError: true };
    }
  }
);

// Start server
async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error("Redis MCP Server running on stdio");
}

main().catch((e) => {
  console.error("Server fatal error:", e);
  process.exit(1);
});
