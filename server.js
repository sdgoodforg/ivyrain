const express = require('express');
const app = express();
app.use(express.static(__dirname, { extensions: ['html'], redirect: true }));
app.get('/healthz', (req, res) => res.type('text/plain').send('ok'));
const port = Number(process.env.PORT) || 3000;
app.listen(port, '0.0.0.0', () => console.log('ivyrain listening on ' + port));
