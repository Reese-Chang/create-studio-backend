-- statement
CREATE TABLE admin_users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT NOT NULL UNIQUE,
  email TEXT NOT NULL DEFAULT '',
  password TEXT NOT NULL,
  is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
  last_login TEXT
);
-- statement
CREATE TABLE admin_sessions (
  id TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES admin_users(id) ON DELETE CASCADE,
  token_hash TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL,
  last_used_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  revoked_at TEXT
);
-- statement
CREATE INDEX sessions_expiry ON admin_sessions(expires_at);
-- statement
CREATE TABLE login_attempts (
  key TEXT PRIMARY KEY,
  failures INTEGER NOT NULL DEFAULT 0,
  expires_at INTEGER NOT NULL,
  lock_until INTEGER NOT NULL DEFAULT 0
);
-- statement
CREATE TABLE revalidation_jobs (
  id TEXT PRIMARY KEY,
  tags TEXT NOT NULL,
  created_at TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0
);
-- statement
CREATE TABLE hero_settings (
  id INTEGER PRIMARY KEY CHECK(id = 1),
  brand_name TEXT NOT NULL,
  subtitle TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL
);
-- statement
INSERT INTO hero_settings VALUES (1, '創造美學
Create Studio', '在日常的流動裡，為自己留一段安靜的時光。我們以細緻的手法與專注的陪伴，讓每一次的停留，都成為照顧自己的溫柔起點。', strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
-- statement
CREATE TABLE banner_slides (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  caption TEXT NOT NULL DEFAULT '',
  image_id TEXT NOT NULL,
  image_alt TEXT NOT NULL,
  sort_order INTEGER NOT NULL DEFAULT 0 CHECK(sort_order >= 0),
  is_active INTEGER NOT NULL DEFAULT 0 CHECK(is_active IN (0,1)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
-- statement
CREATE TABLE about_items (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL DEFAULT '',
  description TEXT NOT NULL DEFAULT '',
  type TEXT NOT NULL DEFAULT 'text' CHECK(type IN ('text','image')),
  image_id TEXT NOT NULL DEFAULT '',
  image_alt TEXT NOT NULL DEFAULT '',
  sort_order INTEGER NOT NULL DEFAULT 0 CHECK(sort_order >= 0),
  is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  CHECK((type = 'text' AND length(trim(title)) > 0) OR (type = 'image' AND length(trim(image_id)) > 0))
);
-- statement
CREATE TABLE service_items (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  price TEXT NOT NULL DEFAULT '',
  url TEXT NOT NULL DEFAULT '',
  images TEXT NOT NULL DEFAULT '[]' CHECK(json_valid(images)),
  sort_order INTEGER NOT NULL DEFAULT 0 CHECK(sort_order >= 0),
  is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
-- statement
CREATE TABLE work_items (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT '眉部設計' CHECK(category IN ('眉部設計','眼部設計','唇部設計')),
  images TEXT NOT NULL DEFAULT '[]' CHECK(json_valid(images)),
  sort_order INTEGER NOT NULL DEFAULT 0 CHECK(sort_order >= 0),
  is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
-- statement
CREATE TABLE review_items (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL DEFAULT '',
  image_id TEXT NOT NULL,
  image_alt TEXT NOT NULL DEFAULT '',
  sort_order INTEGER NOT NULL DEFAULT 0 CHECK(sort_order >= 0),
  is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
-- statement
CREATE TABLE faq_items (
  id TEXT PRIMARY KEY,
  question TEXT NOT NULL,
  answer TEXT NOT NULL,
  sort_order INTEGER NOT NULL DEFAULT 0 CHECK(sort_order >= 0),
  is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
-- statement
CREATE INDEX banner_public ON banner_slides(is_active, sort_order, created_at);
-- statement
CREATE INDEX about_public ON about_items(is_active, sort_order, created_at);
-- statement
CREATE INDEX service_public ON service_items(is_active, sort_order, created_at);
-- statement
CREATE INDEX work_public ON work_items(is_active, sort_order, created_at);
-- statement
CREATE INDEX review_public ON review_items(is_active, sort_order, created_at);
-- statement
CREATE INDEX faq_public ON faq_items(is_active, sort_order, created_at);
-- statement
CREATE TRIGGER banner_max_insert BEFORE INSERT ON banner_slides
WHEN NEW.is_active = 1 AND (SELECT count(*) FROM banner_slides WHERE is_active = 1) >= 6
BEGIN SELECT RAISE(ABORT, 'max_active_slides'); END;
-- statement
CREATE TRIGGER banner_max_update BEFORE UPDATE OF is_active ON banner_slides
WHEN NEW.is_active = 1 AND OLD.is_active = 0 AND (SELECT count(*) FROM banner_slides WHERE is_active = 1) >= 6
BEGIN SELECT RAISE(ABORT, 'max_active_slides'); END;
-- statement
CREATE TRIGGER banner_last_update BEFORE UPDATE OF is_active ON banner_slides
WHEN OLD.is_active = 1 AND NEW.is_active = 0 AND (SELECT count(*) FROM banner_slides WHERE is_active = 1) <= 1
BEGIN SELECT RAISE(ABORT, 'last_active_slide'); END;
-- statement
CREATE TRIGGER banner_last_delete BEFORE DELETE ON banner_slides
WHEN OLD.is_active = 1 AND (SELECT count(*) FROM banner_slides WHERE is_active = 1) <= 1
BEGIN SELECT RAISE(ABORT, 'last_active_slide'); END;
