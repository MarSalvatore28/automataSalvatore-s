const express = require('express');
const router = express.Router();
const {agregarAlCarritoDB} = require("./carrito");

router.post('/agregar', agregarAlCarritoDB);

module.exports = router;