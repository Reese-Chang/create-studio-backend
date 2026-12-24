# 既有前端：每個頁面內的 function

此文件對照本次閱讀的 Next.js 頁面，前端原始碼未在此次後端移植中修改。完整新後端 function 見 architecture.zh-TW.md。

「本機草稿」只存在瀏覽器記憶體，按頁面更新按鈕後才送 API；上傳圖片本身可能在儲存內容前就已完成。關閉未儲存的表單不會自動刪除已上傳物件。

以下列出頁面檔案內的具名 function，包含巢狀手勢監聽器；map／filter／setState 等匿名回呼是它們內部的陣列轉換或畫面更新，匿名 JSX onClick 則呼叫對應 handler 或設定視窗狀態。React useEffect 回呼負責同步伺服器資料、註冊／清理手勢與鍵盤監聽、通知導覽列是否有未儲存變更。

## app/(site)/about/page.tsx

| function | 做什麼 |
| --- | --- |
| [AboutPage](../../create-studio-frontend/src/app/(site)/about/page.tsx#L11) | 取得已上架關於我們內容，組成品牌介紹頁。 |

## app/(site)/faq/page.tsx

| function | 做什麼 |
| --- | --- |
| [FaqPage](../../create-studio-frontend/src/app/(site)/faq/page.tsx#L13) | 取得已上架問題與回答並組成 FAQ 頁。 |

## app/(site)/page.tsx

| function | 做什麼 |
| --- | --- |
| [Home](../../create-studio-frontend/src/app/(site)/page.tsx#L15) | 平行讀取服務、作品、評價及 FAQ，組成首頁；Hero 元件另讀文案與輪播。 |

## app/(site)/reviews/page.tsx

| function | 做什麼 |
| --- | --- |
| [ReviewsPage](../../create-studio-frontend/src/app/(site)/reviews/page.tsx#L12) | 取得已上架評價並組成圖片展示。 |

## app/(site)/services/page.tsx

| function | 做什麼 |
| --- | --- |
| [ServicesPage](../../create-studio-frontend/src/app/(site)/services/page.tsx#L13) | 取得已上架服務並顯示服務介紹／圖片。 |

## app/(site)/works/page.tsx

| function | 做什麼 |
| --- | --- |
| [WorksPage](../../create-studio-frontend/src/app/(site)/works/page.tsx#L13) | 取得已上架作品並顯示分類作品集。 |

## app/(admin)/admin/about/page.tsx

| function | 做什麼 |
| --- | --- |
| [resolveImageUrl](../../create-studio-frontend/src/app/(admin)/admin/about/page.tsx#L20) | 把圖片 ID、R2 key 或既有路徑轉成畫面能顯示的網址；必要時使用預設圖片。 |
| [AboutCardItem](../../create-studio-frontend/src/app/(admin)/admin/about/page.tsx#L37) | 顯示一張關於我們卡片，接收編輯、刪除、上下移動等事件。 |
| [AboutAdminPage](../../create-studio-frontend/src/app/(admin)/admin/about/page.tsx#L193) | 建立關於我們管理頁，管理伺服器清單、本機草稿、表單與儲存狀態。 |
| [handleReorder](../../create-studio-frontend/src/app/(admin)/admin/about/page.tsx#L217) | 接收拖曳後的新清單並更新本機草稿順序。 |
| [handleMove](../../create-studio-frontend/src/app/(admin)/admin/about/page.tsx#L223) | 將項目向上或向下移動；輪播頁立即呼叫排序 API，其餘頁面先保留草稿。 |
| [handleDragEnd](../../create-studio-frontend/src/app/(admin)/admin/about/page.tsx#L235) | 結束拖曳，清除拖曳狀態；排序仍需依該頁儲存流程提交。 |
| [handleToggleActive](../../create-studio-frontend/src/app/(admin)/admin/about/page.tsx#L240) | 切換項目啟用狀態；輪播立即 PATCH，其餘內容先更新本機草稿。 |
| [handleSaveAllChanges](../../create-studio-frontend/src/app/(admin)/admin/about/page.tsx#L274) | 比較伺服器與本機清單，提交新增、修改、刪除及排序，完成後重新取得資料。多個 API 請求不是整頁的單一交易。 |
| [handleConfirmDelete](../../create-studio-frontend/src/app/(admin)/admin/about/page.tsx#L379) | 確認刪除選中項目；輪播立即送 DELETE，其餘內容先從草稿移除，按更新後提交。 |
| [handleOpenAddModal](../../create-studio-frontend/src/app/(admin)/admin/about/page.tsx#L400) | 清空新增表單、錯誤與圖片狀態，開啟新增視窗。 |
| [handleOpenEditModal](../../create-studio-frontend/src/app/(admin)/admin/about/page.tsx#L411) | 把選中項目的內容帶入表單並開啟編輯視窗。 |
| [handleSubmit](../../create-studio-frontend/src/app/(admin)/admin/about/page.tsx#L422) | 阻止瀏覽器預設送表單，檢查必填內容，把新增／編輯內容放入本機清單，等待更新。 |

## app/(admin)/admin/banner-slides/page.tsx

| function | 做什麼 |
| --- | --- |
| [resolveImageUrl](../../create-studio-frontend/src/app/(admin)/admin/banner-slides/page.tsx#L31) | 把圖片 ID、R2 key 或既有路徑轉成畫面能顯示的網址；必要時使用預設圖片。 |
| [BannerSlidesAdminPage](../../create-studio-frontend/src/app/(admin)/admin/banner-slides/page.tsx#L40) | 建立主視覺管理頁，管理品牌文案、輪播清單、上傳與儲存狀態。 |
| [handleCopyChange](../../create-studio-frontend/src/app/(admin)/admin/banner-slides/page.tsx#L73) | 更新本機品牌主標／副標草稿，按更新才送至後端。 |
| [handleMove](../../create-studio-frontend/src/app/(admin)/admin/banner-slides/page.tsx#L83) | 將項目向上或向下移動；輪播頁立即呼叫排序 API，其餘頁面先保留草稿。 |
| [handleToggleActive](../../create-studio-frontend/src/app/(admin)/admin/banner-slides/page.tsx#L110) | 切換項目啟用狀態；輪播立即 PATCH，其餘內容先更新本機草稿。 |
| [handleConfirmDelete](../../create-studio-frontend/src/app/(admin)/admin/banner-slides/page.tsx#L145) | 確認刪除選中項目；輪播立即送 DELETE，其餘內容先從草稿移除，按更新後提交。 |
| [handleLinkChange](../../create-studio-frontend/src/app/(admin)/admin/banner-slides/page.tsx#L169) | 更新輪播 caption 欄位的連結草稿，按更新才儲存。 |
| [handleSave](../../create-studio-frontend/src/app/(admin)/admin/banner-slides/page.tsx#L189) | 提交品牌文案與輪播連結草稿，成功後更新原始狀態並顯示通知。 |
| [handleOpenAddModal](../../create-studio-frontend/src/app/(admin)/admin/banner-slides/page.tsx#L274) | 清空新增表單、錯誤與圖片狀態，開啟新增視窗。 |
| [handleCreateSlide](../../create-studio-frontend/src/app/(admin)/admin/banner-slides/page.tsx#L282) | 檢查已選圖片與替代文字，立即新增啟用輪播並重新讀取清單。 |
| [updateScale](../../create-studio-frontend/src/app/(admin)/admin/banner-slides/page.tsx#L351) | 依容器及視窗寬度調整首頁主視覺預覽縮放比例。 |

## app/(admin)/admin/faq/page.tsx

| function | 做什麼 |
| --- | --- |
| [FaqAdminPage](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L17) | 建立 FAQ 管理頁，管理本機草稿、表單與拖曳排序。 |
| [moveFaqItem](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L45) | 在本機清單把 FAQ 從原位置搬到新位置。 |
| [clearLongPressTimer](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L66) | 取消長按計時，避免手勢結束後仍誤觸拖曳。 |
| [handlePointerDown](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L73) | 區分滑鼠與觸控，觸控長按後進入拖曳狀態。 |
| [onTouchMove](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L91) | 追蹤手指位置與目標卡片，在拖曳期間更新順序並控制捲動。 |
| [onTouchEnd](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L109) | 觸控結束時清除長按計時及拖曳中的索引。 |
| [handleDragStart](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L126) | 記錄滑鼠開始拖曳的項目索引。 |
| [handleDragOver](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L132) | 阻止預設拖曳行為，標記目前滑過的位置。 |
| [handleDrop](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L140) | 取出起點與終點索引並調整本機順序；作品頁此處是表單內圖片排序。 |
| [handleDragEnd](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L149) | 結束拖曳，清除拖曳狀態；排序仍需依該頁儲存流程提交。 |
| [handleToggleActive](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L155) | 切換項目啟用狀態；輪播立即 PATCH，其餘內容先更新本機草稿。 |
| [handleConfirmDelete](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L166) | 確認刪除選中項目；輪播立即送 DELETE，其餘內容先從草稿移除，按更新後提交。 |
| [handleOpenAddModal](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L184) | 清空新增表單、錯誤與圖片狀態，開啟新增視窗。 |
| [handleOpenEditModal](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L192) | 把選中項目的內容帶入表單並開啟編輯視窗。 |
| [handleSubmit](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L200) | 阻止瀏覽器預設送表單，檢查必填內容，把新增／編輯內容放入本機清單，等待更新。 |
| [handleSaveAllChanges](../../create-studio-frontend/src/app/(admin)/admin/faq/page.tsx#L259) | 比較伺服器與本機清單，提交新增、修改、刪除及排序，完成後重新取得資料。多個 API 請求不是整頁的單一交易。 |

## app/(admin)/admin/login/page.tsx

| function | 做什麼 |
| --- | --- |
| [AdminLoginPage](../../create-studio-frontend/src/app/(admin)/admin/login/page.tsx#L16) | 建立登入表單、驗證與錯誤／送出中狀態。 |
| [onSubmit](../../create-studio-frontend/src/app/(admin)/admin/login/page.tsx#L36) | 送帳密到 Next.js 登入 API；成功後安全導向 admin 路徑，失敗顯示錯誤。 |

## app/(admin)/admin/page.tsx

| function | 做什麼 |
| --- | --- |
| [AdminDashboardPage](../../create-studio-frontend/src/app/(admin)/admin/page.tsx#L7) | 讀取目前登入者並顯示管理入口與登出按鈕。 |
| [handleLogout](../../create-studio-frontend/src/app/(admin)/admin/page.tsx#L12) | 呼叫登出 API，成功後返回登入頁並刷新導覽狀態。 |

## app/(admin)/admin/reviews/page.tsx

| function | 做什麼 |
| --- | --- |
| [resolveImageUrl](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L20) | 把圖片 ID、R2 key 或既有路徑轉成畫面能顯示的網址；必要時使用預設圖片。 |
| [ReviewsAdminPage](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L25) | 建立評價管理頁，管理批次上傳、圖片預覽及草稿。 |
| [handlePrevPreview](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L56) | 切換全螢幕預覽至前一張圖片。 |
| [handleNextPreview](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L63) | 切換全螢幕預覽至下一張圖片。 |
| [handleKeyDown](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L73) | 在圖片預覽中處理鍵盤左右切圖與 Escape 關閉。 |
| [handleToggleActive](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L83) | 切換項目啟用狀態；輪播立即 PATCH，其餘內容先更新本機草稿。 |
| [moveReviewItem](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L99) | 在本機清單移動評價圖片。 |
| [clearLongPressTimer](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L120) | 取消長按計時，避免手勢結束後仍誤觸拖曳。 |
| [handlePointerDown](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L127) | 區分滑鼠與觸控，觸控長按後進入拖曳狀態。 |
| [onTouchMove](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L146) | 追蹤手指位置與目標卡片，在拖曳期間更新順序並控制捲動。 |
| [onTouchEnd](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L165) | 觸控結束時清除長按計時及拖曳中的索引。 |
| [handleDragStart](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L190) | 記錄滑鼠開始拖曳的項目索引。 |
| [handleDragOver](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L196) | 阻止預設拖曳行為，標記目前滑過的位置。 |
| [handleDrop](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L204) | 取出起點與終點索引並調整本機順序；作品頁此處是表單內圖片排序。 |
| [handleDragEnd](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L213) | 結束拖曳，清除拖曳狀態；排序仍需依該頁儲存流程提交。 |
| [handleConfirmDelete](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L222) | 確認刪除選中項目；輪播立即送 DELETE，其餘內容先從草稿移除，按更新後提交。 |
| [handleFilesUpload](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L237) | 檢查多個圖片的格式及 10 MB 限制，取得上傳網址、直接上傳，將新圖片加入評價草稿。 |
| [handleSaveAllChanges](../../create-studio-frontend/src/app/(admin)/admin/reviews/page.tsx#L317) | 比較伺服器與本機清單，提交新增、修改、刪除及排序，完成後重新取得資料。多個 API 請求不是整頁的單一交易。 |

## app/(admin)/admin/services/page.tsx

| function | 做什麼 |
| --- | --- |
| [resolveImageUrl](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L21) | 把圖片 ID、R2 key 或既有路徑轉成畫面能顯示的網址；必要時使用預設圖片。 |
| [ImageReorderItem](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L33) | 顯示服務的一張圖片卡片，提供拖曳、預覽、標題／說明編輯等事件。 |
| [ServicesAdminPage](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L207) | 建立服務管理頁，管理價格、連結、多圖表單及草稿。 |
| [moveServiceItem](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L241) | 在本機清單移動服務卡片。 |
| [clearLongPressTimer](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L262) | 取消長按計時，避免手勢結束後仍誤觸拖曳。 |
| [handlePointerDown](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L269) | 區分滑鼠與觸控，觸控長按後進入拖曳狀態。 |
| [onTouchMove](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L287) | 追蹤手指位置與目標卡片，在拖曳期間更新順序並控制捲動。 |
| [onTouchEnd](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L305) | 觸控結束時清除長按計時及拖曳中的索引。 |
| [handleDragStart](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L322) | 記錄滑鼠開始拖曳的項目索引。 |
| [handleDragOver](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L328) | 阻止預設拖曳行為，標記目前滑過的位置。 |
| [handleDrop](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L336) | 取出起點與終點索引並調整本機順序；作品頁此處是表單內圖片排序。 |
| [handleDragEnd](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L345) | 結束拖曳，清除拖曳狀態；排序仍需依該頁儲存流程提交。 |
| [handleToggleActive](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L351) | 切換項目啟用狀態；輪播立即 PATCH，其餘內容先更新本機草稿。 |
| [handleConfirmDelete](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L362) | 確認刪除選中項目；輪播立即送 DELETE，其餘內容先從草稿移除，按更新後提交。 |
| [handlePrevPreview](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L390) | 切換全螢幕預覽至前一張圖片。 |
| [handleNextPreview](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L402) | 切換全螢幕預覽至下一張圖片。 |
| [handleOpenAddModal](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L414) | 清空新增表單、錯誤與圖片狀態，開啟新增視窗。 |
| [handleOpenEditModal](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L424) | 把選中項目的內容帶入表單並開啟編輯視窗。 |
| [handleImageFileChange](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L443) | 檢查 JPG／PNG／WebP 與 10 MB 限制，取得網址並直接上傳，把圖片 ID 加入編輯表單。 |
| [handleConfirmDeleteImage](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L489) | 只從編輯表單移除選中圖片，不會刪除 R2／Images 實體物件。 |
| [handleMoveImage](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L496) | 在服務表單中把圖片向左或向右移動。 |
| [handleImageTitleChange](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L505) | 更新服務表單中指定圖片的標題草稿。 |
| [handleImageDescriptionChange](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L519) | 更新服務表單中指定圖片的說明草稿。 |
| [handleSubmit](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L533) | 阻止瀏覽器預設送表單，檢查必填內容，把新增／編輯內容放入本機清單，等待更新。 |
| [handleSaveAllChanges](../../create-studio-frontend/src/app/(admin)/admin/services/page.tsx#L593) | 比較伺服器與本機清單，提交新增、修改、刪除及排序，完成後重新取得資料。多個 API 請求不是整頁的單一交易。 |

## app/(admin)/admin/works/page.tsx

| function | 做什麼 |
| --- | --- |
| [resolveImageUrl](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L22) | 把圖片 ID、R2 key 或既有路徑轉成畫面能顯示的網址；必要時使用預設圖片。 |
| [WorksAdminPage](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L32) | 建立作品管理頁，管理分類、多圖表單及草稿。 |
| [handleMove](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L58) | 將項目向上或向下移動；輪播頁立即呼叫排序 API，其餘頁面先保留草稿。 |
| [handleToggleActive](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L70) | 切換項目啟用狀態；輪播立即 PATCH，其餘內容先更新本機草稿。 |
| [handleConfirmDelete](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L81) | 確認刪除選中項目；輪播立即送 DELETE，其餘內容先從草稿移除，按更新後提交。 |
| [handlePrevPreview](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L108) | 切換全螢幕預覽至前一張圖片。 |
| [handleNextPreview](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L120) | 切換全螢幕預覽至下一張圖片。 |
| [handleKeyDown](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L134) | 在圖片預覽中處理鍵盤左右切圖與 Escape 關閉。 |
| [toggleExpandWork](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L147) | 切換某一作品卡片的展開狀態。 |
| [handleScrollRow](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L154) | 讓指定作品的圖片橫列向前或向後捲動。 |
| [handleOpenAddModal](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L161) | 清空新增表單、錯誤與圖片狀態，開啟新增視窗。 |
| [handleOpenEditModal](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L170) | 把選中項目的內容帶入表單並開啟編輯視窗。 |
| [handleImageFileChange](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L188) | 檢查 JPG／PNG／WebP 與 10 MB 限制，取得網址並直接上傳，把圖片 ID 加入編輯表單。 |
| [handleConfirmDeleteImage](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L228) | 只從編輯表單移除選中圖片，不會刪除 R2／Images 實體物件。 |
| [moveFormImage](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L245) | 在作品表單的圖片陣列中移動一張圖片。 |
| [handleDragStart](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L256) | 記錄滑鼠開始拖曳的項目索引。 |
| [handleDragOver](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L262) | 阻止預設拖曳行為，標記目前滑過的位置。 |
| [handleDrop](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L270) | 取出起點與終點索引並調整本機順序；作品頁此處是表單內圖片排序。 |
| [handleDragEnd](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L277) | 結束拖曳，清除拖曳狀態；排序仍需依該頁儲存流程提交。 |
| [clearLongPressTimer](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L282) | 取消長按計時，避免手勢結束後仍誤觸拖曳。 |
| [handlePointerDown](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L289) | 區分滑鼠與觸控，觸控長按後進入拖曳狀態。 |
| [onTouchMove](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L308) | 追蹤手指位置與目標卡片，在拖曳期間更新順序並控制捲動。 |
| [onTouchEnd](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L327) | 觸控結束時清除長按計時及拖曳中的索引。 |
| [handleSubmit](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L351) | 阻止瀏覽器預設送表單，檢查必填內容，把新增／編輯內容放入本機清單，等待更新。 |
| [handleSaveAllChanges](../../create-studio-frontend/src/app/(admin)/admin/works/page.tsx#L408) | 比較伺服器與本機清單，提交新增、修改、刪除及排序，完成後重新取得資料。多個 API 請求不是整頁的單一交易。 |

## 頁面共同使用的資料與 API 工具

| function／位置 | 用途 |
| --- | --- |
| lib/server/content.ts → getBannerSlides | 呼叫 public/banner-slides，驗證格式、使用輪播快取標籤，失敗時使用靜態備援 |
| getHeroSettings | 讀主視覺文案，將品牌多行字串拆成 headline，失敗時用預設文案 |
| getAboutItems／getServiceItems／getWorkItems／getReviewItems／getFaqItems | 各自讀取對應 public API、Zod 驗證、標籤快取及備援；新後端維持相同結果格式 |
| lib/server/backend.ts → fetchBackend | 使用 BACKEND_INTERNAL_URL 組網址，注入內部金鑰、選填 Session 與來源 IP，連線故障轉 502 |
| admin/utils/upload.ts → uploadFileToCloudflare | 從網址判斷 R2 PUT 或 Images multipart POST，直接上傳並更新全站載入提示 |
| app/api/admin/[...path]/route.ts → handleProxy | 檢查變更操作的 CSRF、讀 Session Cookie、轉送管理 API；204 不附本文 |
| 同檔 GET／POST／PATCH／PUT／DELETE | 對應 HTTP 方法，轉交 handleProxy；後端目前 CRUD 不提供 PUT |
| app/api/admin/auth/login/route.ts → POST | 登入成功後把後端 token 寫入 httpOnly Cookie，另發 CSRF Cookie；不把 token 回傳瀏覽器 JS |
| app/api/admin/auth/logout/route.ts → POST | 轉送撤銷 Session 並清除登入 Cookie |
| app/api/revalidate/route.ts → safeCompare | 以固定時間比較快取更新祕密 |
| 同檔 POST | 驗證祕密與允許的 tags，逐一呼叫 Next.js revalidateTag 清除快取 |

產生的 RTK Query hooks 是 API 呼叫包裝，負責讀取／mutation、載入狀態及快取失效，不是額外的後端商業規則。各頁的 useApiAdmin…ListQuery 讀清單，CreateMutation 新增，PartialUpdateMutation 部分修改，DestroyMutation 刪除，ReorderCreateMutation 更新排序。
