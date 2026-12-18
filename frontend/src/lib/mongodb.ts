import dns from "node:dns";
import { MongoClient } from "mongodb";

const globalForMongo = globalThis as unknown as {
  _mongoClient?: MongoClient;
};

export function getMongoClient(): MongoClient {
  if (!globalForMongo._mongoClient) {
    const uri = process.env.MONGODB_URI || "mongodb://localhost:27017";
    if (
      uri.startsWith("mongodb+srv://") &&
      dns.getServers().some((s) => s === "127.0.0.1" || s === "::1")
    ) {
      dns.setServers(["8.8.8.8", "1.1.1.1"]);
      dns.promises.setServers(["8.8.8.8", "1.1.1.1"]);
    }
    globalForMongo._mongoClient = new MongoClient(uri);
  }
  return globalForMongo._mongoClient;
}

export function getMongoDb() {
  const dbName = process.env.MONGODB_DB_NAME || "dropout_prediction";
  return getMongoClient().db(dbName);
}
