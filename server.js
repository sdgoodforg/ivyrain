const express = require('express');
const http = require('http');
const WebSocket = require('ws');
const app = express();
app.use(express.static(__dirname, { extensions: ['html'], redirect: true }));
app.get('/healthz', (req, res) => res.type('text/plain').send('ok'));
const server = http.createServer(app);
const wss = new WebSocket.Server({ server, path: '/ws' });
wss.on('connection', (ws) => {
  ws.send('welcome');
  ws.on('message', (data) => ws.send('echo:' + data.toString()));
});
const port = Number(process.env.PORT) || 3000;
server.listen(port, '0.0.0.0', () => console.log('ivyrain listening on ' + port));
