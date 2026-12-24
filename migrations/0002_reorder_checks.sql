-- statement
CREATE TABLE reorder_checks (resource TEXT NOT NULL, item_id TEXT NOT NULL);
-- statement
CREATE TRIGGER reorder_exists BEFORE INSERT ON reorder_checks
WHEN CASE NEW.resource
  WHEN 'banner-slides' THEN NOT EXISTS(SELECT 1 FROM banner_slides WHERE id = NEW.item_id)
  WHEN 'about' THEN NOT EXISTS(SELECT 1 FROM about_items WHERE id = NEW.item_id)
  WHEN 'services' THEN NOT EXISTS(SELECT 1 FROM service_items WHERE id = NEW.item_id)
  WHEN 'works' THEN NOT EXISTS(SELECT 1 FROM work_items WHERE id = NEW.item_id)
  WHEN 'reviews' THEN NOT EXISTS(SELECT 1 FROM review_items WHERE id = NEW.item_id)
  WHEN 'faq' THEN NOT EXISTS(SELECT 1 FROM faq_items WHERE id = NEW.item_id)
  ELSE 1 END
BEGIN SELECT RAISE(ABORT, 'reorder_not_found'); END;
