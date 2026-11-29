const path = require("node:path");

const productRoot = path.resolve(__dirname, "..");

module.exports = {
  apps: [
    {
      name: "ai-pm-growth",
      cwd: productRoot,
      script: "python",
      args: "-m uvicorn main:app --host 127.0.0.1 --port 8787",
      interpreter: "none",
      autorestart: true,
      restart_delay: 2000,
      max_restarts: 100,
      time: true,
      out_file: path.join(productRoot, "logs", "pm2-out.log"),
      error_file: path.join(productRoot, "logs", "pm2-error.log"),
      env: {
        PYTHONUTF8: "1",
        APP_DB_PATH: path.join(productRoot, "data", "product.db"),
      },
    },
  ],
};
