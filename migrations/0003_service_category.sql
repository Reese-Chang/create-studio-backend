-- DEFAULT 同時回填既有服務；CHECK 保護直接寫入 D1 的資料。
ALTER TABLE service_items ADD COLUMN category TEXT NOT NULL DEFAULT 'powder-brows'
  CHECK(category IN ('powder-brows', 'hairline'));
