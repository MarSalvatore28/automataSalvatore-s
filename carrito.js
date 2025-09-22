const pool = require('./db'); // Asegúrate de que el pool esté bien configurado

const agregarAlCarritoDB = async (req, res) => {
    const { sessionId, productos } = req.body;

    if (!sessionId || !productos || !Array.isArray(productos) || productos.length === 0) {
        return res.status(400).json({ success: false, error: 'Faltan datos obligatorios.' });
    }

    let connection;
    try {
        connection = await pool.getConnection();
        await connection.beginTransaction();

        await connection.query('INSERT IGNORE INTO carritos (session_id) VALUES (?)', [sessionId]);

        for (const p of productos) {
            const { productoId, nombreProducto, cantidad, precio } = p;
            await connection.query(
                `INSERT INTO productos_en_carrito (session_id, producto_id, nombre_producto, cantidad, precio)
                 VALUES (?, ?, ?, ?, ?)
                 ON DUPLICATE KEY UPDATE cantidad = cantidad + VALUES(cantidad)`,
                [sessionId, productoId, nombreProducto, cantidad, precio]
            );
        }

        await connection.commit();
        connection.release();

        return res.status(200).json({ success: true, rawMessage: 'Productos agregados en el carrito ¿Te gustaría guardar más productos o pasamos al link de pago?.' });

    } catch (error) {
        console.error('Error al agregar al carrito:', error);
        if (connection) {
            await connection.rollback();
            connection.release();
        }
        return res.status(500).json({ success: false, error: 'Error interno del servidor.' });
    }
};

module.exports = {
    agregarAlCarritoDB
};