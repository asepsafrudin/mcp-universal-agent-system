const Redis = require("ioredis");
const redis = new Redis();

async function run() {
  await redis.set("test_key", "hello");
  const v1 = await redis.get("test_key");
  console.log("get test_key:", v1);
  
  await redis.setex("test_ttl", 2, "world");
  const v2 = await redis.get("test_ttl");
  console.log("get test_ttl:", v2);
  
  console.log("waiting 3 seconds...");
  await new Promise(r => setTimeout(r, 3000));
  
  const v3 = await redis.get("test_ttl");
  console.log("get test_ttl after 3s:", v3);
  
  await redis.publish("test_channel", "pubsub message");
  
  redis.disconnect();
}
run();
