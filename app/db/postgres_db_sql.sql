r--  Create Users
CREATE TABLE users (
    id VARCHAR(32) PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(100),
    name VARCHAR(100) NOT NULL,
    role VARCHAR(20) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL
);

-- Table 2: riders
CREATE TABLE riders (
    user_id VARCHAR(32) PRIMARY KEY,
    capacity INTEGER NOT NULL DEFAULT 2,
    load INTEGER NOT NULL DEFAULT 0,

    CONSTRAINT fk_riders_users
        FOREIGN KEY (user_id)
        REFERENCES users(id),

    CONSTRAINT ck_rider_load
        CHECK (load >= 0 AND load <= capacity)
);

-- Table 3: restaurants
CREATE TABLE restaurants (
    user_id VARCHAR(32) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    lat FLOAT NOT NULL,
    lng FLOAT NOT NULL,

    CONSTRAINT fk_restaurants_users
        FOREIGN KEY (user_id)
        REFERENCES users(id)
);

-- Table Customers

-- 2. Create indexes
CREATE UNIQUE INDEX ix_users_email ON users(email);


-- Add a role constraint.
ALTER TABLE users
ADD CONSTRAINT ck_users_role
CHECK (role IN ('customer', 'restaurant', 'rider', 'admin'));

-- Validate geographic coordinates.
ALTER TABLE restaurants
ADD CONSTRAINT ck_restaurant_lat
CHECK (lat BETWEEN -90 AND 90);

ALTER TABLE restaurants
ADD CONSTRAINT ck_restaurant_lng
CHECK (lng BETWEEN -180 AND 180);

-- rider capacity validation.
-- CHECK (load >= 0 AND load <= capacity)


-- check
SELECT * FROM users;
SELECT * FROM riders;
SELECT * FROM restaurants;
SELECT * FROM orders ;
SELECT * FROM idempotency_keys ;

-- Clear all three table Truncate
TRUNCATE TABLE
    riders,
    restaurants,
    users
RESTART IDENTITY CASCADE;

-- See tables
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;

-- test]
SELECT id, name, email, role
FROM users;

-- see order id 
SELECT id, customer_id, restaurant_id, status, total_cents, created_at
FROM orders
ORDER BY created_at DESC;