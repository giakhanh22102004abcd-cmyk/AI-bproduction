# Đánh giá chi tiết: web nhận yêu cầu và Xưởng dựng phim

Rà soát ngày 04/12/2026 trên toàn bộ kho mã (`web-b-productions/` và `OpenMontage/workshop/`); cập nhật ngày 05/12/2026 sau khi
sửa các mục web còn ghi nhận (mục 8). Tài liệu ghi từng lỗi theo
thứ tự **lỗi → nguyên nhân → đã sửa gì → còn lại gì**, kèm phép kiểm thử giữ cho lỗi không quay lại. Chỗ nào chưa kiểm
chứng được thì ghi rõ là chưa kiểm chứng.

## Mục lục

1. [Phạm vi và cách rà soát](#1-phạm-vi-và-cách-rà-soát)
2. [Kết luận nhanh](#2-kết-luận-nhanh)
3. [Lỗi trong báo cáo kiểm thử phim AI](#3-lỗi-trong-báo-cáo-kiểm-thử-phim-ai)
4. [Prompt hình ảnh: 13 lỗi](#4-prompt-hình-ảnh-13-lỗi)
5. [Khâu kiểm soát trước khi gửi model](#5-khâu-kiểm-soát-trước-khi-gửi-model)
6. [Bộ câu hỏi: đầu vào chưa khớp khâu dựng](#6-bộ-câu-hỏi-đầu-vào-chưa-khớp-khâu-dựng)
7. [Kiểm định take, chữ ghép, mẫu dựng](#7-kiểm-định-take-chữ-ghép-mẫu-dựng)
8. [Web nhận yêu cầu: độ bền và bảo mật](#8-web-nhận-yêu-cầu-độ-bền-và-bảo-mật)
9. [Giao diện hai web](#9-giao-diện-hai-web)
10. [Những gì chưa kiểm chứng được](#10-những-gì-chưa-kiểm-chứng-được)
11. [Việc nên làm tiếp](#11-việc-nên-làm-tiếp)

## 1. Phạm vi và cách rà soát

| Nguồn | Dùng để làm gì |
|---|---|
| Báo cáo kiểm thử nội bộ (10 lỗi kèm ảnh chụp, phần đạt và phần cần cải thiện) | Danh sách lỗi phim AI mà khách hàng nhìn thấy |
| Mã nguồn hai dự án, đọc từng luồng: phiếu → hồ sơ → gói gửi Xưởng → storyboard → prompt → model → kiểm định → xuất phim | Tìm nguyên nhân gốc của từng lỗi |
| Tài liệu chính thức của Google về Veo 3.1 và Nano Banana (liên kết ở cuối README) | Đối chiếu prompt với cách model thật sự nhận đầu vào |
| Một tài liệu đề tài kỹ thuật, khoa học có thiết bị và quy trình thao tác | Thử điền vào phiếu cũ: không có loại video nào hợp, không có chỗ ghi các bước. Không đưa nội dung tài liệu này vào kho mã |
| 10 video quảng cáo mẫu | Đo nhịp cắt, cỡ cảnh, chuyển cảnh, vị trí chữ (xem [CONG_THUC_DUNG.md](CONG_THUC_DUNG.md)) |
| Chạy thử cục bộ hai web với dữ liệu mẫu bịa, chụp màn hình bằng Chrome không giao diện | Kiểm tra bằng mắt giao diện và luồng thao tác |

Không gọi model trả phí nào trong lúc rà soát: mọi đường gọi Vertex AI được thử bằng bộ giả lập trong kiểm thử.

**Thang mức độ:** Nghiêm trọng (khách nhận phim sai hoặc mất dữ liệu), Cao (sai thường gặp, tốn tiền gọi model), Trung bình,
Thấp. **Trạng thái:** ✅ đã sửa và có kiểm thử tự động, ☑️ đã sửa và kiểm tra bằng mắt, ⚠️ ghi nhận, chưa sửa.

## 2. Kết luận nhanh

Điểm dưới đây là nhận định của người rà soát (thang 10), không phải số đo. Cột "Sau" tính cả phần chưa kiểm chứng trên
model thật, nên không có mục nào được điểm tối đa.

| Hạng mục | Trước | Sau | Vì sao |
|---|:---:|:---:|---|
| Đầu vào: bộ câu hỏi và ảnh khách gửi | 4 | 7,5 | Trước: không hỏi chi tiết nào phải giống thật, 3 ảnh chung một loại, không có loại video kỹ thuật, hướng dẫn. Sau: nhóm "Hình ảnh trong video", 4 loại ảnh (tối đa 14 ảnh), loại video mới, hồ sơ tự đối chiếu câu trả lời với ảnh. Còn: không đọc nội dung ảnh, chưa thu văn bản đồng ý của người xuất hiện |
| Prompt hình ảnh | 3 | 7 | 13 lỗi đã sửa (mục 4). Còn: chưa chạy trên Vertex thật để đo chất lượng hình |
| Kiểm soát trước khi gửi model | 1 | 7 | Trước: không có. Sau: 32 loại lỗi chia hai mức chặn và lưu ý, gửi vượt phải ghi lý do, xem trước prompt. Còn: phần đọc chữ là luật từ khóa |
| Kiểm định take (QC) | 3 | 7 | 5 câu hỏi về sản phẩm, vật lý, chữ, nhất quán, tiêu chí của góc; AI soi khung hình cạnh ảnh thật. Còn: AI soi chưa chạy thật |
| Chữ, chuyển cảnh, hậu kỳ | 3 | 6,5 | Chữ ghép khi xuất phim thay cho chữ do model vẽ; 8 mẫu dựng đo từ video mẫu. Còn: chưa có chữ động kiểu Remotion/HyperFrames, chưa tự khớp nhịp nhạc |
| Gọi API Vertex | 4 | 6,5 | Mất một lần hỏi trạng thái không còn làm hỏng lượt tạo; lỗi nói rõ thử lại có ích không. Còn: chưa thử với dịch vụ thật |
| Độ bền và bảo mật web nhận yêu cầu | 6 | 8,5 | 12 lỗi sửa ngày 04/12 và 10 mục sửa ngày 05/12 (phiếu dở tự xóa sau 30 ngày, đếm đoán mã duyệt trong cơ sở dữ liệu, thu hồi phiên khi đăng xuất, ảnh Docker không chạy bằng root…), đều có kiểm thử. Còn: chưa đặt `PROXY_HOPS` trên bản đang chạy, các câu lệnh mới chưa chạy trên PostgreSQL, ảnh Docker chưa dựng thử |

## 3. Lỗi trong báo cáo kiểm thử phim AI

| # | Lỗi khách thấy | Mức | Nguyên nhân gốc | Đã sửa | Còn lại |
|---|---|---|---|---|---|
| 1 | Màn hình laptop tách làm hai, sai ảnh tham chiếu | Nghiêm trọng | Xưởng chỉ gửi cho model video chữ và khung đầu, không gửi ảnh tham chiếu; khung đầu cũng không được dặn ảnh nào là sản phẩm thật. Kiểm định chỉ nhìn độ nét | ✅ Prompt khung đầu nói rõ từng ảnh kèm (mục 4); góc có sản phẩm mà chưa có khung đầu dựng từ ảnh thật, cũng không gửi ảnh thật làm ảnh tham chiếu cho Veo 3.1, thì bị **chặn** (`NO_FIRST_FRAME`); tiêu chí kiểm định "Vật lý và chuyển động" hỏi đúng chuyện màn hình liền, bàn phím, dây cắm | Model vẫn có thể sai; người dựng hoặc AI soi phải loại take |
| 2 | Bàn phím sai | Cao | Như trên; thêm nữa: không có câu nào hỏi khách chi tiết nào phải đúng | ✅ Câu 53 và 57 hỏi chi tiết phải giống thật (hình dáng, nút bấm, cổng cắm, màn hình…); góc có vật dễ vẽ sai (bàn phím, dây cáp, dây sạc, cổng cắm, phích cắm…) mà chưa có khung đầu được **lưu ý** (`FRAGILE_OBJECT`) | Như trên |
| 3 | Dây sạc cắm sai cổng | Cao | Như trên | ✅ Như trên, cộng câu hỏi "Nút bấm, cổng cắm, dây và phụ kiện" | Như trên |
| 4 | Chữ chưa đạt chất lượng quảng cáo; chữ chưa gây ấn tượng | Cao | Chữ, số, giá được viết vào prompt nên model video tự vẽ chữ: chữ méo, sai dấu | ✅ Mọi prompt dặn không vẽ chữ; tên sản phẩm không còn trong ngoặc kép; số điện thoại, web, email, giá trong mô tả hình bị **chặn**; chữ trên phim là **chữ ghép** do Xưởng đặt khi xuất (mục 7) | Kiểu chữ ghép còn đơn giản (mờ vào, mờ ra), chưa có chữ động |
| 5 | Logo "B Productions" hiện ra dù khách không yêu cầu | Nghiêm trọng | Tên studio nằm trong phần mô tả thương hiệu gửi kèm prompt, nên model vẽ thành logo | ✅ Tên studio không bao giờ gửi tới model (có kiểm thử riêng); logo không bao giờ gửi làm ảnh tham chiếu; logo của chính khách chỉ được **ghép** ở góc phim và màn kết | — |
| 6 | Logo và sản phẩm không đồng nhất giữa hai cảnh | Nghiêm trọng | Mỗi cảnh tạo riêng từ chữ, không có ảnh neo chung | ✅ Ảnh thật của khách gắn vào từng khung đầu (tối đa 3 ảnh mỗi khung); luật "một thiết kế sản phẩm suốt phim"; tiêu chí kiểm định "Nhất quán với storyboard"; với Veo 3.1 và Veo 3.1 Fast, góc dài 8 giây, người dựng bật được **Gửi ảnh thật làm ảnh tham chiếu**: clip nhận thẳng tối đa 3 ảnh thật của sản phẩm (`referenceImages`, loại `asset`) thay cho khung đầu, nên các góc bám cùng những ảnh đó (mục 4) | Ảnh tham chiếu chưa chạy trên Vertex thật: chưa đo sản phẩm giữ đúng tới đâu; vài điểm trong tài liệu của Google còn chưa xác nhận (mục 10, 11) |
| 7 | Chuyển cảnh sơ sài | Trung bình | Chỉ có cắt thẳng mặc định, độ dài góc theo độ dài clip model trả về | ✅ 8 mẫu dựng đo từ video mẫu: độ dài từng góc, cảnh chớp 0,16 giây, chồng mờ, loé trắng, trượt; dòng thời gian tính đúng từng khung hình | Chưa khớp nhịp nhạc tự động (mẫu chỉ ghi nhịp mỗi phút) |
| 8 | Lỗi gọi API ("không nhận được phản hồi") | Cao | Một lần hỏi trạng thái bị rớt mạng làm hỏng cả lượt tạo; lỗi không nói có nên thử lại không | ✅ Rớt một lần hỏi không kết thúc lượt; chờ quá lâu thì dừng và chỉ cách xử lý; lỗi ghi rõ thử lại có ích hay không; một góc bị từ chối không làm dừng cả lô, mất kết nối thì dừng cả lô | Chưa thử với Vertex thật |
| 9 | QC chỉ nhìn chất lượng hình, không nhìn sản phẩm, chuyển động vật lý | Cao | Kiểm định chỉ có một điểm chất lượng chung | ✅ 5 câu hỏi kiểm định, AI soi 3 khung hình cạnh ảnh thật và được phép trả lời "không chắc"; xuất phim dừng khi có take không đạt, trừ khi người dựng xác nhận | AI soi chưa chạy thật |
| 10 | Chữ và hiệu ứng không nên để model video tạo | Cao | Như lỗi 4 | ✅ Như lỗi 4; chuyển cảnh, chữ, logo, màn kết đều làm ở bước xuất phim bằng FFmpeg | — |
| 11 | Nội dung, thông điệp theo từng loại video chưa rõ | Trung bình | Storyboard dùng một cách kể cho mọi loại video | ✅ Mỗi loại video có cách kể riêng gửi cho model lập storyboard (có kiểm thử cho từng loại, gồm loại mới "Hướng dẫn, kỹ thuật, khoa học") | Chất lượng kịch bản phụ thuộc model lập storyboard, chưa đo |
| 12 | Chưa tận dụng bộ kỹ năng hậu kỳ (Remotion, HyperFrames) cho chữ và chuyển cảnh | Trung bình | Xưởng chỉ ghép clip | ☑️ Một phần: chữ ghép, chuyển cảnh, màn kết làm bằng FFmpeg trong Xưởng | ⚠️ Chưa nối Remotion/HyperFrames |

## 4. Prompt hình ảnh: 13 lỗi

Đường đi của hình trong Xưởng: **ảnh thật của khách → khung đầu (Nano Banana) → clip (Veo hoặc Gemini Omni)**. Theo đường này
model video nhận chữ cùng khung đầu và khung cuối, nên sản phẩm có đúng hay không được quyết định ở khung đầu. Với Veo 3.1 và
Veo 3.1 Fast còn đường thứ hai, người dựng bật cho từng góc: **ảnh thật của khách → clip**, ảnh gửi thẳng làm ảnh tham chiếu
(xem cuối mục).

Những điều đã đối chiếu trên tài liệu chính thức của Google (liên kết trong README):

- Veo 3.1 và Veo 3.1 Fast ghi ngôn ngữ prompt là tiếng Anh.
- Hướng dẫn Veo: mô tả điều không muốn có qua phần loại trừ (`negativePrompt`); quy trình khung đầu, khung cuối.
- Ảnh đầu vào cho clip từ ảnh: tối đa 20 MB, nên từ 720p trở lên.
- Ảnh tham chiếu (`referenceImages`) có trên Veo 3.1 và Veo 3.1 Fast, không có trên bản Lite: tối đa 3 ảnh loại `asset` (vật
  hay người cần giữ đúng), bắt buộc kèm prompt, không gửi chung với ảnh đầu (`image`), video hay ảnh cuối (`lastFrame`). Trang
  Veo 3.1 ghi clip 8 giây khi có ảnh tham chiếu; với Veo 3.1 Fast trang không ghi độ dài (**chưa xác nhận**, Xưởng cũng chỉ
  gửi 8 giây). Tài liệu không ghi giới hạn cỡ ảnh tham chiếu, cũng không nói có tạo tiếng (`generateAudio`) kèm ảnh tham chiếu
  được không (**chưa xác nhận**). Các trang không ghi ngày cập nhật; đọc tháng 12/2026.
- Hướng dẫn Nano Banana: nói rõ điều gì phải giữ y nguyên; tối đa 14 ảnh tham chiếu; chữ cần vẽ thì đặt trong ngoặc kép
  (ngược lại, chữ không muốn vẽ thì đừng đặt trong ngoặc kép); nên dùng câu khẳng định; tạo khung hình bằng Nano Banana rồi
  đưa sang Veo.
- Google không công bố độ dài tối đa của prompt Veo 3.1. Ngân sách 6.000 ký tự cho prompt clip, 2.400 và 1.800 ký tự cho phần
  mô tả thương hiệu là **số của Xưởng**, không phải giới hạn của Google.

| # | Lỗi | Hậu quả | Đã sửa (✅ có kiểm thử) |
|---|---|---|---|
| 1 | Prompt khung đầu ghép các phần không có nhãn và gửi cả bản mô tả thương hiệu (tới khoảng 9.000 ký tự) | Model không phân biệt được đâu là ràng buộc, đâu là bối cảnh | Prompt chia mục có nhãn; phần mô tả thương hiệu được cắt theo ngân sách |
| 2 | Ảnh kèm theo không được giải thích | Model không biết ảnh nào là sản phẩm thật, ảnh nào chỉ để lấy ánh sáng | Prompt nói từng ảnh theo đúng thứ tự đính kèm: ảnh thật thì giữ hình dáng, màu, nhãn; ảnh phong cách chỉ lấy ánh sáng và màu |
| 3 | Câu "không vẽ chữ" mâu thuẫn với câu "giữ y nguyên bố cục nhãn" | Model hoặc xóa nhãn, hoặc vẽ thêm chữ | Tách rõ: nhãn có sẵn trên sản phẩm trong ảnh thật giữ như ảnh; không thêm chữ mới |
| 4 | Không nói ảnh là khung đầu của một clip | Ảnh bố cục kín, không chừa chỗ cho chuyển động | Prompt nói đây là khung đầu tiên của clip, tỉ lệ khung |
| 5 | Ô mô tả hình bắt đầu bằng mã yêu cầu (ví dụ "[R3]") và gửi nguyên | Model có thể vẽ "R3" | Bỏ mã yêu cầu khỏi mọi prompt |
| 6 | Phần "tránh" không có nhãn | Model đọc như mô tả cần vẽ | Có nhãn; với Veo gửi qua `negativePrompt` |
| 7 | Góc có ảnh tham chiếu nhưng chưa có khung đầu vẫn tạo clip | Clip tạo từ chữ, sản phẩm bị vẽ lại | Bị chặn (`NO_FIRST_FRAME`): tạo khung đầu từ ảnh thật, duyệt, rồi mới tạo clip; hoặc, với Veo 3.1 và Veo 3.1 Fast ở góc 8 giây, gửi chính ảnh thật làm ảnh tham chiếu |
| 8 | Không có ảnh sản phẩm thật | Mọi cảnh sản phẩm là hình AI tự nghĩ | Phiếu xin ảnh thật; Xưởng lưu ý `NO_SUBJECT_PHOTO`, `UNANCHORED_SUBJECT`; hồ sơ nhắc nhân viên hỏi lại khách |
| 9 | Mọi ảnh khách gửi chung một vai trò | Ảnh phong cách bị dùng như sản phẩm, logo bị gửi cho model | 4 vai trò: ảnh thật, logo, ảnh phong cách, ảnh chụp màn hình; Xưởng giữ đúng vai trò khi nhận hồ sơ |
| 10 | Tên sản phẩm đặt trong ngoặc kép | Theo hướng dẫn Nano Banana, chữ trong ngoặc kép là chữ cần vẽ | Bỏ ngoặc kép; tên chỉ để model hiểu ngữ cảnh, kèm câu "không bao giờ viết ra" |
| 11 | Veo chỉ nhận tiếng Anh mà vẫn gửi câu tiếng Việt | Veo hiểu sai hoặc bỏ qua | Với Veo chỉ gửi các ô tiếng Anh; ô nào còn tiếng Việt thì lưu ý `VEO_NOT_ENGLISH`, lời thoại tiếng Việt thì lưu ý `VEO_VIETNAMESE_SPEECH` |
| 12 | Ràng buộc cứng nằm cuối, sau bản mô tả thương hiệu | Prompt dài thì phần quan trọng nhất ở xa nhất | Ràng buộc của góc đặt trước; prompt dài thì bỏ phần mô tả thương hiệu trước, không cắt phần của góc |
| 13 | Luật của góc bảo model video "giống ảnh tham chiếu" | Clip không kèm ảnh tham chiếu nào, câu này vô nghĩa | Prompt clip chỉ nói tới ảnh tham chiếu khi ảnh thật thật sự được gửi kèm (đường ảnh tham chiếu của Veo 3.1, có mục riêng nói từng ảnh là gì); còn lại sản phẩm đã nằm trong khung đầu |

Thêm một cách dựng không cần model: **Dựng từ ảnh thật**. Góc có màn hình ứng dụng, tài liệu, hoặc cần giống ảnh tuyệt đối
thì Xưởng dựng clip từ chính ảnh đó (tiến gần, lùi ra, đứng yên, cuộn ảnh dài) bằng FFmpeg: không tốn tiền, chữ và giao diện
giữ nguyên. Ảnh chụp màn hình và ảnh phong cách không bao giờ được gửi cho model làm khung đầu.

**Gửi ảnh thật làm ảnh tham chiếu** (thêm ngày 05/12/2026, chỉ cho Veo 3.1 và Veo 3.1 Fast): lựa chọn của từng góc, ở **Sửa góc →
Ảnh tham chiếu cho Veo 3.1**. Khi dùng được, clip gửi ảnh thật của khách kèm prompt (`referenceImages`, loại `asset`) thay cho
khung đầu, khung cuối, nên góc không cần tạo khung đầu trước (bản nháp cũng bỏ bước tạo khung đầu của góc đó).

- Chỉ gửi ảnh loại "Ảnh thật của sản phẩm, địa điểm" hoặc "Đạo cụ" (ảnh khách gửi qua web mà không gắn nhãn thuộc loại đầu)
  trong số ảnh đã đánh dấu ở góc, tối đa 3 ảnh, theo thứ tự gắn vào góc. Logo, ảnh phong cách, ảnh chụp màn hình và mọi loại ảnh khác (nhân
  vật, bối cảnh, ảnh khung hình) không bao giờ được gửi làm ảnh tham chiếu.
- Ảnh gửi nguyên khung, không cắt theo tỉ lệ clip (sản phẩm phải còn đủ), thu nhỏ còn cạnh dài nhất 1.280 điểm ảnh, dạng JPEG.
- Prompt clip có thêm mục "Reference images, in order" nói từng ảnh là gì, và dặn: một sản phẩm duy nhất, giữ đúng hình dáng,
  màu, bao bì, nhãn suốt clip; chỉ lấy vật, không lấy nền, ánh sáng, tay hay người trong ảnh; chữ in trên sản phẩm giữ như ảnh,
  không thêm chữ nào khác. Góc không gửi ảnh tham chiếu thì prompt không nhắc tới ảnh tham chiếu.
- Model khác (Gemini Omni, Veo 3.1 Lite), góc không dài đúng 8 giây, hoặc góc chưa đánh dấu ảnh thật nào: Xưởng tự quay về cách
  cũ (khung đầu dựng từ ảnh thật), lưu ý `REFERENCE_FALLBACK` nói lý do, và luật chặn `NO_FIRST_FRAME` áp dụng như cũ.
- Hộp báo giá ghi số ảnh tham chiếu của từng góc; Xem prompt và khối thông tin của góc ghi tên từng ảnh; cả ba ghi rõ không gửi
  ảnh đầu. Báo giá tính như clip thường cùng model, cùng độ dài: giá riêng cho clip có ảnh tham chiếu chưa đối chiếu với bảng giá
  của Google (**chưa xác nhận**).
- Lớp chặn cuối trong `workshop/vertex.py`: yêu cầu trái luật của Google (model khác, độ dài khác, quá 3 ảnh, kèm ảnh đầu hay ảnh
  cuối) bị từ chối trước khi gửi; lượt tạo ghi thất bại, không gọi Vertex.
- Vật dễ sai cấu tạo vẫn được lưu ý (`FRAGILE_OBJECT`): ảnh tham chiếu giữ đúng sản phẩm, không giữ cách cắm hay cách cầm.

Kiểm thử: `OpenMontage/tests/workshop/test_reference_images.py` (19), bằng bộ giả lập Vertex, cho cả đường ảnh tham chiếu lẫn
đường quay về khung đầu.

## 5. Khâu kiểm soát trước khi gửi model

Trước đây Xưởng gửi bất cứ prompt nào lên model. Nay mỗi lần báo giá và tạo khung đầu, tạo clip đều đi qua
`workshop/control.py`:

- **Chặn**: nút gửi bị khóa. Người dựng vẫn gửi được nếu đánh dấu "Vẫn gửi dù kiểm soát prompt đang chặn" và ghi lý do
  (tối thiểu 8 ký tự). Lý do, mã lỗi, các góc được ghi vào dự án (giữ 40 lượt gần nhất).
- **Lưu ý**: hiện trên góc và trong hộp báo giá, không khóa nút.
- **Xem prompt sẽ gửi**: mở đúng prompt khung đầu, prompt clip, ảnh kèm theo thứ tự và phần loại trừ trước khi trả tiền.

| Mã | Mức | Khi nào |
|---|---|---|
| `AI_REFUSED` | Chặn | Khách trả lời không đồng ý dùng AI |
| `NO_REVIEWER` | Chặn (sức khỏe, an toàn) / Lưu ý (kỹ thuật) | Nội dung cần chuyên môn mà hồ sơ chưa có người duyệt |
| `SAFETY_UNDECLARED` | Lưu ý | Nội dung có từ liên quan an toàn, sức khỏe nhưng khách không khai mức độ |
| `NO_SUBJECT_PHOTO` | Lưu ý | Thư viện chưa có ảnh thật của sản phẩm |
| `NO_SCREEN_CAPTURE` | Lưu ý | Khách muốn có màn hình nhưng chưa có ảnh chụp màn hình |
| `STEP_MISSING`, `STEP_ORDER` | Lưu ý | Bước khách ghi chưa có trong góc nào, hoặc sai thứ tự |
| `NO_FIRST_FRAME`, `FRAME_WITHOUT_PHOTO` | Chặn | Góc có sản phẩm mà khung đầu không dựng từ ảnh thật (góc gửi ảnh thật làm ảnh tham chiếu cho Veo 3.1 thì không cần khung đầu) |
| `UNANCHORED_SUBJECT` | Lưu ý | Góc có sản phẩm nhưng không có ảnh thật nào để bám |
| `REFERENCE_FALLBACK` | Lưu ý | Góc bật gửi ảnh thật làm ảnh tham chiếu nhưng model, độ dài hoặc ảnh không hợp: clip tạo theo cách cũ, từ khung đầu |
| `PHONE_`, `LINK_`, `MAIL_`, `PRICE_IN_PROMPT` | Chặn (phim của khách) | Số điện thoại, web, email, giá trong mô tả hình |
| `QUOTED_WORDS`, `ASKS_FOR_LETTERING`, `INTERFACE_IN_SHOT` | Lưu ý | Chữ trong ngoặc kép, yêu cầu vẽ chữ, giao diện trong cảnh |
| `FRAGILE_OBJECT` | Lưu ý | Vật dễ vẽ sai (bàn phím, dây cáp, cổng cắm, phích cắm…) mà clip không bắt đầu từ khung đầu đã duyệt (kể cả khi gửi ảnh tham chiếu) |
| `PEOPLE_NOT_ALLOWED`, `FACE_NOT_ALLOWED`, `REAL_PEOPLE_ONLY` | Chặn | Cảnh trái với câu trả lời của khách về người xuất hiện |
| `CHARACTER_PHOTO` | Lưu ý | Ảnh nhân vật dùng khi khách không muốn người thật |
| `UNBACKED_CLAIM` | Lưu ý | Lời quảng cáo khách chưa từng nói (số 1, tốt nhất, chứng nhận, chữa khỏi, khuyến mãi…) |
| `THIN_SHOT` | Lưu ý | Góc còn sơ sài |
| `STILL_MISSING`, `STILL_SHOT` | Chặn | Góc dựng từ ảnh thật nhưng ảnh đã mất, hoặc lại xin tạo khung đầu |
| `DIALOGUE_TOO_LONG`, `CAMERA_MOVES`, `PROMPT_TOO_LONG` | Lưu ý | Lời thoại dài hơn thời lượng, hai kiểu chuyển động máy trong một góc, prompt quá ngân sách |
| `VEO_NOT_ENGLISH`, `VEO_VIETNAMESE_SPEECH` | Lưu ý | Gửi Veo nội dung tiếng Việt |

**Giới hạn của khâu kiểm soát (nói thẳng):**

- Phần đọc chữ là luật từ khóa và biểu thức chính quy. Đã có kiểm thử cho các câu dễ nhầm (ví dụ "hand cream", "the label
  faces the camera", "1080p", "8 s" không bị bắt nhầm), nhưng vẫn có thể bắt nhầm hoặc bỏ sót câu viết lạ.
- Tốc độ đọc 3,5 âm tiết mỗi giây và các ngân sách ký tự là số Xưởng tự chọn.
- Ngôn ngữ chỉ được kiểm tra cho Veo. Prompt gửi Nano Banana và Gemini Omni vẫn có thể có ô tiếng Việt.
- Khâu này không nhìn ảnh. Ảnh sai vẫn phải được loại ở bước kiểm định take.

## 6. Bộ câu hỏi: đầu vào chưa khớp khâu dựng

**Lỗ hổng của bộ cũ (52 câu, 8 loại video):**

| Lỗ hổng | Hậu quả ở khâu dựng |
|---|---|
| Không hỏi chi tiết nào phải giống thật | Model tự đoán nút bấm, cổng cắm, nhãn |
| Tối đa 3 ảnh, chung một loại; ảnh tham khảo phong cách lẫn với ảnh sản phẩm | Ảnh phong cách bị dùng như sản phẩm |
| Không hỏi ai xuất hiện, bối cảnh ở đâu | Model tự thêm người, người thật bị thay bằng người AI |
| Ý tưởng, video mẫu chỉ là ô đánh dấu | Không biết cảnh bắt buộc, thứ tự |
| Không hỏi màn hình ứng dụng, phần mềm | Model vẽ giao diện sai |
| Không có loại video cho nội dung kỹ thuật, hướng dẫn, nghiên cứu; không có chỗ ghi các bước | Phim hướng dẫn thiếu bước, sai thứ tự, không ai duyệt chuyên môn |
| Câu trả lời "không đồng ý dùng AI" không tới được Xưởng | Xưởng vẫn tạo hình bằng AI |

**Bộ mới (`web-b-productions/cau_hoi.json`, phiên bản 2026-12-04): 60 câu, 9 loại video, mỗi loại 24 đến 28 câu.**

- Nhóm mới **"Hình ảnh trong video"** sau nhóm hình thức:
  - Câu 53 (sản phẩm, mạng xã hội, hướng dẫn): chi tiết nào phải đúng như ảnh thật, mô tả hình dáng, cách dùng.
  - Câu 54 (mọi loại): ai xuất hiện (không người, chỉ bàn tay, người mẫu AI, người thật của đơn vị) và bối cảnh.
  - Câu 55 (mọi loại): ý tưởng, cảnh bắt buộc theo thứ tự, video mẫu, điều thích ở video mẫu; ô gửi ảnh phong cách.
  - Câu 56 (mọi loại): có màn hình ứng dụng, phần mềm, web không; ô gửi ảnh chụp màn hình thật.
  - Câu 57 (các loại còn lại): những gì phải đúng như thật (thiết bị, trụ sở, đồng phục, người thật, biển hiệu).
- Loại video mới **"Hướng dẫn, kỹ thuật, khoa học"** với câu 58 (chủ đề, loại nội dung, mục đích, người xem), câu 59 (các bước
  theo đúng thứ tự, mỗi bước một dòng; tài liệu chuẩn; lỗi hay gặp) và câu 60 (mức độ rủi ro, người duyệt chuyên môn). Câu 59, 60
  cũng có trong loại "Đào tạo".
- **4 ô ảnh theo vai trò**: ảnh thật của sản phẩm, địa điểm (6), logo (1), ảnh phong cách (3), ảnh chụp màn hình (4); tối đa
  14 ảnh một phiếu, chọn nhiều ảnh một lần. Tên tệp trong gói gửi Xưởng mang tiền tố theo vai trò; Xưởng đọc vai trò từ
  `snapshot.json` chứ không từ tên tệp. Gói quá dung lượng thì giữ trước logo, ảnh thật, ảnh màn hình, sau cùng ảnh phong cách.
- **Hồ sơ tự đối chiếu** câu trả lời với ảnh đã gửi và hiện "lưu ý về hình ảnh cần hỏi lại khách": muốn giống thật mà không có
  ảnh thật; chọn có màn hình mà không có ảnh chụp màn hình (và ngược lại); muốn người thật mà cách làm không có quay thực tế;
  cần văn bản đồng ý của người xuất hiện; không đồng ý dùng AI mà lại chọn người mẫu AI hoặc video bằng AI. Phần này không
  chặn gửi duyệt.
- **Lựa chọn được bảo vệ**: các câu trả lời mà Xưởng và phần đối chiếu dựa vào đúng câu chữ (ví dụ "Không đồng ý" dùng AI,
  "Người thật của đơn vị…", "Không có màn hình nào") không đổi tên hay xóa được trong trang sửa câu hỏi; máy chủ từ chối bản
  sửa và nói lý do.
- **Bộ câu hỏi nhân viên đã sửa** vẫn nhận câu, loại video, nhóm mới của tệp gốc; ô ảnh (có ảnh, nhãn, vai trò) luôn theo tệp
  gốc. Mã phiên bản gồm cả phiên bản của tệp, nên trang khách đang mở cũng nhận bộ mới (trước đây trang giữ bộ cũ và khách bị
  báo thiếu một câu không có trên màn hình).
- Bản dịch tiếng Nhật, tiếng Anh cho mọi chữ mới.

Kiểm thử: `tests/test_regressions.py` (giới hạn từng vai trò ảnh, câu ảnh có ở mọi loại, lựa chọn được bảo vệ, trang đang
mở nhận câu mới) và `tests/test_ho_so.py` (vai trò ảnh tới Xưởng, gói ảnh khi quá dung lượng, lưu ý hình ảnh).

**Còn lại:**

- ⚠️ Bộ câu hỏi nhân viên đã sửa trước đây vẫn giữ bản riêng của các câu cũ (chữ của câu cũ không tự cập nhật theo tệp).
- ⚠️ Phiếu gửi trước 04/12/2026: ảnh không có vai trò được coi là ảnh thật, có thể lẫn ảnh tham khảo.
- ⚠️ Phiếu web không thu văn bản đồng ý của người xuất hiện; hồ sơ chỉ nhắc nhân viên.
- ⚠️ Một địa chỉ mạng mở tối đa 8 phiếu mỗi giờ (giữ nguyên như cũ); văn phòng dùng chung mạng có thể chạm giới hạn.

## 7. Kiểm định take, chữ ghép, mẫu dựng

**Kiểm định take** (`workshop/quality.py`): mỗi take trả lời 5 câu hỏi, đạt khi cả 5 đều đạt.

| Câu hỏi | Nhìn gì |
|---|---|
| Sản phẩm đúng mẫu | Hình dáng, màu, bao bì, nhãn, phụ kiện giống ảnh thật; thiết kế không đổi suốt clip |
| Vật lý và chuyển động | Màn hình liền, bàn phím đúng bố cục, dây cắm đúng cổng, tay đủ ngón, vật không xuyên qua nhau |
| Không có chữ, logo do AI vẽ | Không có chữ, số, logo nào do model vẽ |
| Nhất quán với storyboard | Đúng cỡ cảnh, bối cảnh, ánh sáng của góc |
| Đạt tiêu chí của góc | Đúng điều ghi ở "Kiểm khi duyệt" của góc |

AI soi 3 khung hình của take cạnh ảnh thật của khách và được phép trả lời "không chắc". Xuất phim dừng khi có take không đạt,
trừ khi người dựng xác nhận.

**Chữ ghép** (`workshop/titles.py`): chữ lấy từ storyboard, sửa được; mỗi dòng đi theo góc của nó và đứng đủ lâu để đọc; đặt
trong vùng an toàn mà giao diện mạng xã hội để trống (phần trên, giữa, dưới); `|` xuống dòng, `^` dòng chữ nhỏ, `*từ*` nhấn
mạnh; mờ vào, mờ ra. Vùng an toàn là số Xưởng tự chọn, vì các nền tảng không công bố lề cố định.

**Mẫu dựng** (`workshop/recipes.py`): 8 mẫu đo từ video mẫu, dùng cho storyboard (model ghi phần của clip được giữ lại) và cho
bản dựng (đặt độ dài và chuyển cảnh cho góc có sẵn). Chi tiết ở [CONG_THUC_DUNG.md](CONG_THUC_DUNG.md).

**Bản xuất** (sửa ngày 04/12/2026): mỗi bản xuất ghi "dấu vân tay" của bản dựng nó chiếu (thứ tự, độ dài, take, chuyển cảnh,
chữ, logo, âm thanh). Màn hình xem trước và danh sách bản xuất báo "Khác bản dựng hiện tại" khi phim đã sửa sau lần xuất đó;
trước đây bản xuất cũ vẫn được chiếu như "Cả phim" mà không có dấu hiệu gì. Độ dài dự án ghi thêm màn kết logo (ví dụ
"00:27 + 2,5s màn kết logo"), để không nhầm với độ dài phim xuất ra. Bản xuất làm trước bản sửa này không có dấu vân tay và
không hiện nhãn.

Kiểm thử: `OpenMontage/tests/workshop/test_craft.py` (25), `test_control.py` (33) và `test_reference_images.py` (19, ảnh tham
chiếu của Veo 3.1, mục 4), cùng các kiểm thử sẵn có của Xưởng: 165 kiểm thử của thư mục `tests/workshop`.

## 8. Web nhận yêu cầu: độ bền và bảo mật

**Đã sửa, mỗi lỗi một kiểm thử trong `web-b-productions/tests/test_hardening.py`:**

| Lỗi | Mức | Đã sửa |
|---|---|---|
| Ký tự điều khiển trong câu trả lời làm hỏng tệp Excel xuất ra | Trung bình | Lọc ký tự không hợp lệ khi xuất |
| JSON lạ làm máy chủ báo lỗi 500 | Trung bình | Trả lỗi rõ ràng |
| Cookie phiên lạ làm trang nhân viên lỗi | Trung bình | Coi như chưa đăng nhập |
| Nhập đúng mật khẩu vẫn bị tính là một lần đoán sai | Thấp | Đúng mật khẩu thì xóa bộ đếm |
| Kiểm tra số ảnh tối đa sau khi đã giải mã ảnh | Trung bình | Kiểm tra trước khi giải mã |
| Tải ảnh không giới hạn theo địa chỉ | Cao | 60 ảnh mỗi giờ một địa chỉ |
| Sau proxy của Cloud Run, địa chỉ khách lấy từ phần đầu `X-Forwarded-For`, phần do người gửi tự điền | Cao | Đọc đúng chặng do proxy thêm vào (`PROXY_HOPS`) |
| Khóa gửi sang Xưởng đi theo chuyển hướng sang máy khác | Cao | Không theo chuyển hướng, báo lỗi cấu hình |
| Xưởng trả lời lạ làm lỗi khó hiểu | Thấp | Báo lỗi rõ |
| Đường gửi hồ sơ sang Xưởng không mã hóa mà không ai biết | Trung bình | Trang Bảo mật của nhân viên báo khi không dùng HTTPS (máy trong mạng nội bộ vẫn được) |
| Chân trang ghi cứng một số liên hệ; `/index.html` trả khuôn trang chưa điền | Thấp | Số liên hệ lấy từ `STUDIO_CONTACT`; `/index.html` chuyển về `/` |
| Mã người duyệt có khoảng trắng thừa bị coi là sai, trong khi trang đã bỏ khoảng trắng | Thấp | Bỏ khoảng trắng ở cả hai phía |

**Đã sửa ngày 05/12/2026** (các mục lần rà soát 04/12 ghi "chưa sửa"; kiểm thử trong `test_hardening.py`, `test_regressions.py`,
`test_ho_so.py`, `test_tu_dien.py`, cùng thư mục `web-b-productions/tests/`):

| Vấn đề | Mức | Đã sửa |
|---|---|---|
| Phiếu khách mở mà không gửi (bản nháp, có thể có tên, số điện thoại) không bao giờ tự xóa | Cao | ✅ Không có thay đổi nào trong 30 ngày (`DRAFT_DAYS`) thì xóa hẳn cùng ảnh, lịch sử, hồ sơ đi kèm; chỉ giữ số đếm theo ngày và phần khách đang dừng để thống kê không tụt. Việc dọn chạy khi nhân viên mở danh sách và khi khách mở trang (Cloud Run tắt máy chủ lúc vắng khách), tối đa 6 giờ một lần. `/chinh-sach` ghi rõ 30 ngày |
| Danh sách nhân viên mặc định trộn phiếu đang dở với phiếu đã gửi | Thấp | ✅ Mặc định lọc "Đã gửi"; phiếu dở xem ở "Đang dở" hoặc "Tất cả" |
| Số liên hệ mặc định trong mã khác `.env.example` | Trung bình | ✅ Thống nhất `0938248891` |
| `dia_chi_trang` tin `X-Forwarded-Host` cả khi không đứng sau proxy | Trung bình | ✅ Chỉ tin khi máy trung gian ghi đè tiêu đề này (Vercel; máy chủ riêng có `TRUST_PROXY`). Trên Cloud Run, Render không bao giờ tin mà dùng `Host`, vì Cloud Run chuyển nguyên tiêu đề khách tự gửi; bản đang chạy có đặt `TRUST_PROXY=true` nên luật này cần thiết. Kiểm tra trang gốc của yêu cầu (chống CSRF) theo cùng luật |
| Số lần đoán mã người duyệt chỉ đếm trong bộ nhớ của một máy chủ | Trung bình | ✅ Đếm trong cơ sở dữ liệu (bảng `nhap_ma_duyet`), trong một giao dịch có khóa: nhiều bản máy chủ hay khởi động lại không lách được |
| Kiểm tra phiên bản bộ câu hỏi khi nhân viên lưu không nguyên tử; đăng xuất chỉ xóa cookie | Thấp | ✅ Lưu bộ câu hỏi và danh sách video mẫu: so phiên bản và thêm bản mới trong cùng một giao dịch có khóa. Đăng xuất ghi mã băm của phiên vào bảng `phien_thu_hoi`: cookie bị chép cũng nhận 401. Cookie đổi định dạng nên sau khi triển khai mọi máy đăng nhập lại một lần |
| Ảnh Docker chạy bằng root, không có `HEALTHCHECK`; giá trị mặc định khi triển khai phụ thuộc biến `VERCEL`, `RENDER` | Trung bình | ✅ Người dùng riêng (UID 10001), `HEALTHCHECK` gọi `/api/suc-khoe`, `.dockerignore` chỉ giữ tệp máy chủ cần. Tự nhận ra Cloud Run qua `K_SERVICE`; từ chối chạy SQLite trên Cloud Run, Vercel, Render. ⚠️ Ảnh chưa được dựng thử (mục 10) |
| Trang `xem-lai.html` chưa dịch; công cụ tạo từ điển dịch không nằm trong kho | Thấp | ✅ Trang khách xem lại có tiếng Nhật, Anh. Từ điển `web/tu-dien.js` sửa tay; `cong-cu/kiem_tu_dien.py` tìm câu khách thấy còn thiếu bản dịch (930 câu hiện đủ) và báo `?v=` đúng của tệp |
| Hộp thoại của trang nhân viên không giữ tiêu điểm bàn phím; ô chọn nhỏ trên điện thoại | Thấp | ✅ Tab, Shift+Tab đi vòng trong hộp, Esc đóng, tiêu điểm trở về nút đã mở hộp; trên điện thoại ô nhập, ô chọn chữ 16 px, cao ít nhất 44 px |
| Nghi vấn: mã QR in khổ lớn không giới hạn tần suất; ảnh bìa nhân viên tải lên không giới hạn kích thước gói; bẫy chống máy (honeypot) có thể bắt nhầm tiện ích tự điền | Thấp | ✅ Mã QR: bản in 30, bản khác 300 lần mỗi giờ một địa chỉ (429). Ảnh bìa quá nặng bị từ chối (413) trước khi đọc hết. Ô bẫy chỉ bỏ phiếu khi kèm dấu hiệu máy (gửi quá nhanh sau khi mở trang); chỉ ô bẫy có chữ thì vẫn nhận và ghi lịch sử "Nghi máy tự động gửi" |
| Rà soát lại các bản sửa trên: mở địa chỉ thử `--tag thu` (dùng chung cơ sở dữ liệu) cũng chạy việc dọn, xóa hẳn phiếu dở, thùng rác trên dữ liệu thật trước khi chuyển khách; dọn lỗi làm danh sách nhân viên báo lỗi | Cao | ✅ Địa chỉ thử của Cloud Run (`<nhãn>---…run.app`, đọc từ `Host`) không dọn và không tính lượt 6 giờ; dọn lỗi chỉ ghi tên lỗi; số đếm phiếu đã xóa ghi theo một thứ tự cố định để hai bản máy chủ dọn cùng lúc không khóa chéo |
| Rà soát lại: đăng xuất lúc cơ sở dữ liệu lỗi trả 500, không xóa cookie; chỉ đọc dòng `X-Forwarded-For` đầu; bỏ ảnh phiếu đã gửi báo như phiếu không còn; tệp `?v=` do trang của bản máy chủ khác xin được giữ một năm; tên khách, tên studio trong câu dịch bị đem tra từ điển ("Nam" thành "Men"); trang cảm ơn còn dòng nội bộ "Gộp từ yêu cầu tư vấn nhanh", tên mẫu ở tư vấn nhanh không dịch được | Thấp | ✅ Đăng xuất thử ghi lại một lần, vẫn lỗi thì vẫn xóa cookie, trả 503 `CHUA_THU_HOI`, trang nhân viên báo cả khi đang ở thẻ khác; đọc mọi dòng `X-Forwarded-For`; bỏ ảnh phiếu đã gửi: 409 `DA_GUI`; mã `?v=` dài 12 ký tự, `immutable` chỉ khi đúng mã tệp đang trả (bản trước 05/12 dùng 10 ký tự nên hai bản không giữ nhầm tệp của nhau), thêm hai ô ẩn giữ mã cũ cho `app.js` bản trước; phần giữ nguyên văn ghi ở phần tử thứ tư của mẫu trong `tu-dien.js`; `/api/xac-nhan` và trang cảm ơn trả thêm `phan` theo từng ô; trang cảm ơn bỏ dòng nội bộ |

**Còn lại:**

| Vấn đề | Mức | Đề xuất |
|---|---|---|
| Hành vi `X-Forwarded-For` của Cloud Run lấy từ nguồn cộng đồng, không phải tài liệu chính thức; bản đang chạy chưa đặt `PROXY_HOPS` | Trung bình | Đặt `PROXY_HOPS=1` (gọi thẳng Cloud Run), rồi xem địa chỉ ở thẻ Bảo mật của trang nhân viên. Không tự đặt theo `K_SERVICE` vì có load balancer phía trước thì số đúng là 2 |
| Giới hạn tần suất theo địa chỉ (mở phiếu, tải ảnh, mã QR) đếm trong bộ nhớ của từng bản máy chủ | Thấp | Cloud Run chạy nhiều bản thì mức thật cao hơn số ghi; chuyển vào cơ sở dữ liệu nếu bị lạm dụng |
| Các câu lệnh mới (`FOR UPDATE SKIP LOCKED`, khóa tư vấn `pg_advisory_xact_lock`, bảng mới) mới chạy kiểm thử trên SQLite | Trung bình | Chạy bộ kiểm thử trên PostgreSQL 16 trước khi triển khai |
| Lần dọn đầu tiên ở địa chỉ chạy thật sau khi chuyển khách sang bản mới (bước 4 trong `AGENTS.md`; mở địa chỉ thử `--tag thu` không dọn) xóa mọi phiếu dở đã quá 30 ngày, không lấy lại được, kể cả khi quay lại bản cũ | — | Cần giữ thì lọc "Đang dở", tải Excel và tạo bản sao lưu Cloud SQL trước bước chuyển khách |

## 9. Giao diện hai web

Giao diện Xưởng trong kho mã này đã dùng nền sáng và logo B PRODUCTIONS giống web khách (khác ảnh chụp giao diện tối trong báo
cáo cũ). Phần thêm mới (khối kiểm soát, xem prompt, dựng từ ảnh thật, kiểm định, chữ ghép, mẫu dựng, ảnh tham chiếu cho Veo 3.1) chỉ dùng bảng màu giấy,
đá, than và màu đen của logo.

Lỗi giao diện đã sửa (☑️ kiểm tra bằng ảnh chụp, gói nén JS/CSS đã tạo lại):

- Thanh tiến độ của phiếu dính trên đầu bị lệch khi trang đổi chiều cao.
- Chữ gợi ý trong ô nhiều dòng không được dịch sang tiếng Nhật, tiếng Anh.
- Thanh tiến độ trên điện thoại và viền tiêu điểm của nút gửi ảnh thiếu tương phản.
- Ô nhiều dòng chỉ hiện 3 dòng: nay cao dần theo chữ (tới khoảng 60% màn hình) để khách đọc lại cả danh sách bước.
- Ảnh có nhãn (logo, phong cách) ở trang nhân viên hở một dải trắng dưới đáy.
- Xưởng: bản xuất cũ chiếu như phim hiện tại; độ dài dự án không tính màn kết logo (mục 7).

## 10. Những gì chưa kiểm chứng được

- Không gọi Vertex AI thật (không có tài khoản, không chi tiền): chất lượng hình của prompt mới, `negativePrompt`, AI soi take,
  cơ chế thử lại chỉ được thử bằng bộ giả lập.
- Ảnh tham chiếu của Veo 3.1 (mục 4) cũng chỉ thử bằng bộ giả lập. Chưa xác nhận: Veo 3.1 Fast có nhận độ dài khác 8 giây khi có
  ảnh tham chiếu không; Vertex có nhận tạo tiếng (`generateAudio`) kèm ảnh tham chiếu không (Xưởng vẫn gửi như clip thường; nếu bị
  từ chối, lượt tạo báo lỗi của Google); ảnh tham chiếu được lớn tới đâu; giá clip có ảnh tham chiếu có khác clip thường không;
  sản phẩm giữ đúng tới đâu so với cách khung đầu. Giao diện (hộp Sửa góc, Xem prompt, hộp dự toán, khối thông tin của góc) đã
  xem trên trình duyệt với một dự án dữ liệu bịa trong thư mục tạm, không gửi gì lên Google. 165 kiểm thử của `tests/workshop`
  qua với `google-auth` thật (2.63.3, cài vào một môi trường ảo tạm ngoài kho mã).
- Storyboard của dự án mẫu do người viết tay, clip mẫu do máy tạo cục bộ, không phải clip của model.
- Remotion, HyperFrames chưa chạy; ảnh Docker chưa được dựng (máy rà soát không dựng ảnh), kể cả bản 05/12 chạy bằng người dùng
  riêng; máy chủ đang chạy thật có thể ở phiên bản khác kho mã.
- Các sửa ngày 05/12 cho web (mục 8) mới chạy kiểm thử trên SQLite: khóa dòng `FOR UPDATE SKIP LOCKED`, khóa tư vấn
  `pg_advisory_xact_lock` và các bảng mới chưa chạy trên PostgreSQL. Tiêu đề `X-Forwarded-For`, `X-Forwarded-Host` thật của Cloud
  Run chưa được xem trên dịch vụ đang chạy.
- Gói nén JS/CSS được tạo lại bằng esbuild có sẵn trên máy rà soát và Chrome thay cho Playwright (đã đối chiếu: ra cùng kết quả
  trên bản gốc). Công cụ của dự án vẫn là `python cong-cu/dong_goi.py`.
- Bản dịch tiếng Nhật, tiếng Anh cần người bản ngữ đọc lại.
- Vùng an toàn của chữ, tốc độ đọc, ngân sách prompt là số tự chọn.

## 11. Việc nên làm tiếp

1. Chạy một dự án thật trên Vertex: khung đầu từ ảnh thật → clip, chấm theo 5 câu kiểm định, ghi tỉ lệ take đạt.
2. Chạy thử trên Vertex thật lựa chọn gửi ảnh thật làm ảnh tham chiếu (Veo 3.1, Veo 3.1 Fast, góc 8 giây): so với cách khung
   đầu trên cùng một góc, chấm theo 5 câu kiểm định, và xác nhận các điểm còn bỏ ngỏ ở mục 10 (tiếng, độ dài của bản Fast, giá).
3. Đặt `PROXY_HOPS=1` trên Cloud Run rồi xem thẻ Bảo mật; chạy bộ kiểm thử web trên PostgreSQL 16 và dựng thử ảnh Docker
   trước khi triển khai bản 05/12; trước bước chuyển khách, tải Excel "Đang dở" và sao lưu Cloud SQL (`AGENTS.md`, bước 4). (Tự xóa bản nháp, thống nhất `STUDIO_CONTACT`: đã làm ngày 05/12, mục 8.)
4. Khớp điểm cắt với nhịp nhạc tự động thay vì chỉ ghi nhịp mỗi phút.
5. Chữ động và chuyển cảnh qua Remotion hoặc HyperFrames cho chữ ghép.
6. Thu văn bản đồng ý của người xuất hiện ngay trong quy trình.
7. Nếu bị lạm dụng: chuyển các giới hạn tần suất theo địa chỉ (mở phiếu, ảnh, mã QR) từ bộ nhớ vào cơ sở dữ liệu. (Đếm đoán mã
   duyệt trong cơ sở dữ liệu, ảnh Docker chạy bằng người dùng riêng có `HEALTHCHECK`: đã làm ngày 05/12, mục 8.)
