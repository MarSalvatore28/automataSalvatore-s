const pool = require('./db'); // Asegúrate de que el pool esté bien configurado

const agregarAlCarritoDB = async (req, res) => {
    const { sessionId, productoId, nombreProducto, cantidad, precio } = req.body;

    // Validación básica de los datos recibidos
    if (!sessionId || !productoId || !cantidad || !precio) {
        return res.status(400).json({ success: false, error: 'Faltan datos obligatorios.' });
    }

    let connection;
    try {
        connection = await pool.getConnection();
        await connection.beginTransaction();

        // 1. Verificar si el carrito existe. Si no, crearlo.
        await connection.query(
            'INSERT IGNORE INTO carritos (session_id) VALUES (?)',
            [sessionId]
        );

        // 2. Insertar o actualizar el producto en el carrito.
        // Asume que la combinación (session_id, producto_id) es una clave única.
        await connection.query(
            `INSERT INTO productos_en_carrito (session_id, producto_id, nombre_producto, cantidad, precio)
             VALUES (?, ?, ?, ?, ?)
             ON DUPLICATE KEY UPDATE cantidad = cantidad + VALUES(cantidad)`,
            [sessionId, productoId, nombreProducto, cantidad, precio]
        );

        // 3. Confirmar la transacción
        await connection.commit();
        connection.release();

        return res.status(200).json({ success: true, message: 'Producto agregado o actualizado en el carrito.' });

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