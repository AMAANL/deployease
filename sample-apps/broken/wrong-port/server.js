const express = require("express");
const app = express();
// Deliberately listens on localhost:9999 instead of 0.0.0.0:$PORT
app.get("/", (_req, res) => res.send("Wrong port!"));
app.listen(9999, "127.0.0.1");
