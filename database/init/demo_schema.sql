CREATE TABLE IF NOT EXISTS categories (
    id INT PRIMARY KEY COMMENT '分类编号',
    name VARCHAR(80) NOT NULL COMMENT '分类名称'
) COMMENT='商品分类';

CREATE TABLE IF NOT EXISTS customers (
    id INT PRIMARY KEY COMMENT '客户编号',
    name VARCHAR(100) NOT NULL COMMENT '模拟客户名称',
    created_at DATETIME NOT NULL COMMENT '注册时间'
) COMMENT='演示客户';

CREATE TABLE IF NOT EXISTS products (
    id INT PRIMARY KEY COMMENT '商品编号',
    name VARCHAR(120) NOT NULL COMMENT '商品名称',
    category_id INT NOT NULL COMMENT '所属分类',
    price DECIMAL(12,2) NOT NULL COMMENT '商品单价，人民币元',
    created_at DATETIME NOT NULL COMMENT '上架时间',
    FOREIGN KEY (category_id) REFERENCES categories(id)
) COMMENT='商品目录';

CREATE TABLE IF NOT EXISTS orders (
    id INT PRIMARY KEY COMMENT '订单编号',
    customer_id INT NOT NULL COMMENT '客户编号',
    total_amount DECIMAL(12,2) NOT NULL COMMENT '订单明细金额之和，人民币元',
    status VARCHAR(20) NOT NULL COMMENT 'paid/completed/cancelled/pending',
    created_at DATETIME NOT NULL COMMENT '下单时间',
    INDEX ix_orders_created_at (created_at),
    FOREIGN KEY (customer_id) REFERENCES customers(id)
) COMMENT='订单；有效销售仅统计 paid 和 completed';

CREATE TABLE IF NOT EXISTS order_items (
    id INT PRIMARY KEY COMMENT '明细编号',
    order_id INT NOT NULL COMMENT '所属订单',
    product_id INT NOT NULL COMMENT '商品编号',
    quantity INT NOT NULL COMMENT '购买数量',
    unit_price DECIMAL(12,2) NOT NULL COMMENT '成交单价，人民币元',
    FOREIGN KEY (order_id) REFERENCES orders(id),
    FOREIGN KEY (product_id) REFERENCES products(id)
) COMMENT='订单明细';
