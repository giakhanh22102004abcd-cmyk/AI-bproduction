# Xưởng Dựng Phim

Ứng dụng chạy trên máy chủ (`python -m workshop serve`) và lưu nội dung vào thư mục **projects**. Lập storyboard, phụ đề và Agent đều gọi qua API: Gemini (Vertex AI, dùng Service Account JSON), Claude (API key Anthropic) hoặc ChatGPT (API key OpenAI). Chọn nhà cung cấp trong **Kết nối và cài đặt**.

## Chạy trên máy chủ

| Biến môi trường | Ý nghĩa |
|---|---|
| `GOOGLE_APPLICATION_CREDENTIALS` | Đường dẫn Service Account JSON trên máy chủ |
| `GOOGLE_CLOUD_PROJECT` | Project ID Google Cloud |
| `XDP_PASSWORD` | Mật khẩu trang đăng nhập. Không đặt thì không có đăng nhập (chỉ dùng trên máy riêng) |
| `XDP_HOST`, `XDP_PORT` | Địa chỉ lắng nghe, mặc định `127.0.0.1:8767` |
| `XDP_COOKIE_SECURE` | Đặt `1` khi chạy qua HTTPS |
| `XDP_ALLOWED_HOSTS` | Tên miền công khai (cách nhau dấu phẩy) khi chạy sau reverse proxy HTTPS, ví dụ Caddy |
| `XDP_INTAKE_TOKEN` | Khoá nhận hồ sơ từ web B Productions (nút "Gửi sang Xưởng"). Để trống thì `/workshop/intake` không mở. Phải trùng `XUONG_TOKEN` bên web |

Trên máy ảo Google Cloud, giữ `XDP_HOST=127.0.0.1` và mở bằng đường hầm SSH: `ssh -L 8767:localhost:8767 <user>@<ip>`, rồi vào `http://localhost:8767/workshop`.

Phần dưới đây mô tả cách dùng giao diện. Chỗ nào nhắc tới Codex thì nay là model AI đã chọn trong cài đặt.

Giao diện Xưởng dùng chung nhận diện với web B PRODUCTIONS: logo, phông chữ Inter, màu giấy trắng, đá ấm và mực than. Logo, phông chữ và biểu tượng trang nằm trong `workshop/ui/brand/`. Trang đăng nhập nhúng sẵn logo và phông chữ trong chính trang đó, nên khi đặt `XDP_PASSWORD` vẫn không có tệp nào đọc được trước khi đăng nhập.

## Phim của khách: thương hiệu, chất lượng sản phẩm, logo và nhạc

Hồ sơ gửi từ web B Productions mang theo câu trả lời của khách về thương hiệu: sản phẩm, từng điểm mạnh, điều chứng minh chất lượng, vị trí logo, tên thương hiệu, slogan, màu và nhạc. Khi mở dự án, hộp **Thương hiệu, chất lượng sản phẩm và nhạc** dưới dòng thời gian liệt kê các ý này và cho biết dự án đã có logo, đã có nhạc hay chưa.

- **Storyboard**. Model AI nhận các ý trên cùng quy tắc cho phim quảng cáo: sản phẩm xuất hiện sớm và rõ, mỗi điểm mạnh một góc quay cho thấy được bằng hình, kết bằng lời kêu gọi hành động, và không tự thêm chứng nhận, số liệu hay đánh giá mà khách không nêu. Ảnh thật của sản phẩm do khách gửi là ảnh kèm khi tạo khung đầu, để sản phẩm trong phim giống thật (xem mục **Ảnh thật, prompt hình ảnh và kiểm soát trước khi gửi model**).
- **Logo**. AI không vẽ logo và chữ. Tệp logo của khách giữ nguyên nền trong suốt và được ghép vào phim ở bước **Xuất phim**: ở góc màn hình suốt phim, ở màn hình kết kèm slogan, hoặc cả hai. Web đã đánh dấu sẵn tệp logo khách gửi; với dự án khác, chọn **Nhập tệp → Logo thương hiệu**. Hộp **Xuất phim** chọn sẵn theo ý khách và cho đổi vị trí, góc đặt logo. Màn hình kết dài 2 giây với phim tới 20 giây, 2,5 giây với phim tới 60 giây và 3 giây với phim dài hơn; storyboard chừa sẵn khoảng này để tổng thời lượng đúng yêu cầu của khách. Dự án chưa có tệp logo hiện cảnh báo ở đầu trang, và bản xuất khi đó ghi **Thiếu logo**.
- **Nhạc**. Storyboard viết một **định hướng nhạc nền** (không khí, nhịp, nhạc cụ, chỗ lên xuống) theo lựa chọn của khách, xem ở mục **Âm thanh**. Các clip AI được yêu cầu không tự chèn nhạc, để một bản nhạc chạy liền suốt phim thay vì đứt ở từng chỗ cắt. Nhập bản nhạc với vai trò **Nhạc nền**: lớp nhạc tự lặp, hạ khi lớp thoại phát, chạy tiếp dưới màn hình kết và nhỏ dần trong 1,5 giây cuối. Nếu khách chọn không dùng nhạc, phim chỉ có tiếng hiện trường và lời thoại.
- **Phụ đề tự động** dựng từ dòng thời gian cũng ghép logo như bản xuất thường.

Hồ sơ lập trước khi web có các câu hỏi này vẫn mở được: Xưởng lấy tên dự án làm sản phẩm, và khi có tệp logo thì mặc định thêm màn hình kết (phim cho feed mạng xã hội thêm cả logo ở góc màn hình).

## Phim của khách: đề bài sản xuất, đối chiếu yêu cầu và nơi đăng

Khi hồ sơ từ web vào Xưởng, dự án mở sẵn một **đề bài sản xuất** thay cho bản brief ngắn. Xưởng dựng đề bài từ câu trả lời đã xác nhận của khách, gồm tám phần và một phụ lục:

1. **Phim cần đạt**: loại video, ngành, thành phẩm (khung hình, thời lượng, bao nhiêu giây cảnh quay và bao nhiêu giây màn hình kết), mục đích, người xem, nơi đăng.
2. **Nội dung phải có trong phim**: mỗi ý của khách là một mục có mã R1, R2…: phần mở đầu, sản phẩm hoặc chủ đề, từng điểm mạnh, nội dung riêng của loại video (nội dung cần nói, vị trí tuyển, chủ đề đào tạo, sự kiện), điều người xem cần nhớ, điều chứng minh chất lượng, lời kêu gọi hành động, thông tin ghi trên hình.
3. **Mạch phim gợi ý**: số góc quay và độ dài mỗi góc theo model đang chọn; các mốc giây cho mở đầu, nội dung chính, chứng minh và kết, mỗi mốc ghi mã yêu cầu đặt ở đó.
4. **Nguyên tắc theo nơi đăng** (xem bên dưới).
5. **Hình ảnh và thương hiệu**: tư liệu khách gửi, tên thương hiệu, màu, logo đã có hay chưa và ghép ở đâu.
6. **Âm thanh**: ngôn ngữ, giọng đọc, nhạc khách chọn.
7. **Khách chưa nêu**: những điều khách để trống, để người làm không tự thêm.
8. **Tiêu chí duyệt** storyboard và phim.

Phụ lục chép nguyên các mục câu trả lời đã xác nhận trong hồ sơ.

Đề bài hiện trong hộp **Lập storyboard với AI** và sửa được trước khi lập. Danh sách yêu cầu, quỹ thời gian và mạch phim trong prompt gửi model được tính lại từ cài đặt hiện tại của dự án mỗi lần lập, nên đổi thời lượng hay model thì storyboard theo số mới.

- **Storyboard phải trả lời từng yêu cầu.** Prompt đi theo thứ tự: quỹ thời gian, mạch phim, danh sách yêu cầu, chuẩn chi tiết của mỗi góc quay (cỡ cảnh, ống kính, góc máy, ánh sáng, hậu cảnh, chuyển động theo từng giây, khung hình kết, tiêu chí duyệt), bảng đối chiếu, chữ ghép và gợi ý khi đăng, rồi tự kiểm. Với phim của khách, góc quay nào viết phần bố cục hoặc chuyển động dưới 30 ký tự thì storyboard bị từ chối và cần lập lại.
- **Hộp Yêu cầu của khách trong phim** dưới dòng thời gian cho biết mỗi mục nằm ở góc quay nào; bấm mã góc để mở góc đó. Mục storyboard chưa thể hiện được đánh dấu đỏ, và dòng **Storyboard chờ duyệt** nhắc các mã còn thiếu. Xưởng không khóa nút duyệt: người duyệt quyết định sửa góc, lập lại hay chấp nhận. Bảng chi tiết của mỗi góc có mục **Yêu cầu của khách ở góc này**, và prompt tạo clip của góc đó ghi rõ góc phải cho thấy điều gì. Góc đầu và góc cuối có thêm yêu cầu riêng: góc đầu vào thẳng chủ thể, góc cuối dừng ở khung hình gọn để nối sang màn hình kết.
- **Nguyên tắc theo nơi đăng.** Xưởng xếp phim vào một trong ba nhóm theo nơi khách đăng, khung hình và thời lượng:
  - *Video ngắn trên feed* (TikTok, Reels, Shorts, Zalo, Facebook, Instagram; phim dọc hoặc dài tới 90 giây): khung hình đầu là hook, thấy sản phẩm hoặc vấn đề của người xem trong 1 đến 3 giây; cứ 2 đến 3 giây có hình mới hoặc thông tin mới; dồn về một điểm rơi gần cuối; có một điều đáng lưu hoặc gửi cho bạn bè; không xin like, follow; hình gốc. Phim không có màn hình kết thì góc cuối có thể khớp góc đầu để lượt xem lại chạy liền.
  - *Video người xem chủ động mở* (YouTube, video ngang dài): thấy kết quả hoặc hình ảnh chính trong 15 giây đầu (phim ngắn thì sớm hơn), không mở bằng đoạn giới thiệu logo, tiêu đề và thumbnail đúng với nội dung, cứ 20 đến 30 giây có một lý do mới để xem tiếp.
  - *Phim xem có chủ đích* (website, sự kiện, gửi khách, nội bộ): ưu tiên rõ ràng, mỗi cảnh một ý.
- **Hộp Chữ ghép và gợi ý khi đăng** (dưới dòng thời gian và ở mục **Bản xuất**): storyboard viết sẵn từng dòng chữ cần ghép kèm số góc quay (chứng nhận, số liệu, lời kêu gọi, thông tin liên hệ, đúng nguyên văn của khách), caption hoặc tiêu đề, từ khóa, hashtag, ảnh bìa hoặc thumbnail. Các dòng "Chữ trên màn hình · góc N" trở thành mục **Chữ ghép trên phim**, sửa được và được Xưởng ghép lên phim khi xuất (xem mục **Kiểm định take, chữ ghép và mẫu dựng**); nút **Sao chép** chép phần caption, từ khóa và ảnh bìa còn lại. Phần **Nhắc khi đăng** ghi các việc cần kiểm: bật nhãn nội dung do AI tạo, không dùng hashtag chung chung, xem biểu đồ giữ chân sau khi đăng.

Các nguyên tắc theo nơi đăng lấy từ tài liệu cơ chế xếp hạng video (TikTok, YouTube, YouTube Shorts) của B Productions ngày 03/12/2026 và nằm trong `workshop/brand.py` (`platform_rules`, `platform_notes`, `posting_reminders`). Khi nền tảng đổi cách xếp hạng thì sửa ở đó.

Dự án của khách lập trước bản này vẫn mở và xuất như cũ; hộp đối chiếu và phần gợi ý khi đăng có nội dung sau khi lập lại storyboard.

## Phim của khách: ảnh thật, prompt hình ảnh và kiểm soát trước khi gửi model

Hình sai thường sai từ trước khi gửi: model không biết ảnh kèm theo là gì, bị bảo vẽ thứ nó không vẽ được (chữ, giao diện), hoặc phải tự nghĩ ra sản phẩm vì không có ảnh thật. Ba phần dưới đây xử lý từng nguyên nhân.

**1. Mỗi ảnh có một vai trò.** Chọn ở **Nhập tệp → Loại tư liệu**; hồ sơ từ web đã đánh dấu sẵn theo ô khách tải ảnh lên.

| Loại ảnh | Dùng để làm gì | Gửi cho model? |
|---|---|---|
| Ảnh thật của sản phẩm, địa điểm | Khung đầu được dựng theo đúng ảnh này: hình dáng, tỉ lệ, màu, chất liệu, bao bì, nhãn | Có, kèm khi tạo khung đầu; với Veo 3.1 có thể gửi thẳng làm ảnh tham chiếu của clip (mục 5) |
| Ảnh phong cách | Chỉ lấy ánh sáng, bảng màu, không khí; không chép vật thể, người hay bố cục | Có, kèm khi tạo khung đầu; không làm khung đầu, không làm ảnh tham chiếu của clip |
| Ảnh chụp màn hình thật | Dựng thẳng thành clip (mục 3) | Không bao giờ |
| Logo thương hiệu | Ghép ở bước Xuất phim | Không bao giờ |

**2. Prompt có nhãn từng phần.** Bấm **Xem prompt** ở một góc để đọc đúng nội dung sẽ gửi.

- *Khung đầu* (Nano Banana 2.1): câu yêu cầu, rồi "đây là khung đầu của một clip", rồi từng ảnh kèm theo thứ tự và vai trò của nó ("Image 1 is a real photo sent by the customer…"), góc quay, bố cục, phần cần giữ, phần cần tránh, luật về sản phẩm và con người, luật về chữ, và nền phim ở cuối. Mã yêu cầu (R1, R2…) và dấu ngoặc kép được bỏ khỏi prompt, vì model ảnh vẽ chữ trong ngoặc kép lên hình.
- *Clip* (Gemini Omni hoặc Veo): theo cách mặc định, clip được gửi chữ cùng ảnh đầu, ảnh cuối, không kèm ảnh tham chiếu. Vì vậy prompt bắt đầu bằng "bắt đầu đúng ở ảnh đầu kèm theo, không thêm, bớt hay vẽ lại", rồi chuyển động, máy quay, bố cục, âm thanh, lời thoại, các luật, và nền phim ở cuối. Xưởng dành 6.000 ký tự cho một prompt clip: phần nền phim được rút cho vừa, và khi riêng các ô của góc đã vượt mức thì Xưởng báo để rút gọn. Con số 6.000 là ngân sách của Xưởng: Google không công bố giới hạn độ dài prompt cho Veo. Góc gửi ảnh thật làm ảnh tham chiếu cho Veo 3.1 (mục 5) thì không có phần ảnh đầu: thay vào đó là mục "Reference images, in order" nói từng ảnh là gì, kèm luật giữ đúng một sản phẩm như trong ảnh, chỉ lấy vật chứ không lấy nền, ánh sáng hay bàn tay trong ảnh. Góc không gửi ảnh tham chiếu thì prompt không nhắc tới ảnh tham chiếu.
- *Veo chỉ nhận tiếng Anh.* Khi dự án dùng Veo, ô **Ý đồ khung hình** (tiếng Việt, cho người duyệt) không được gửi nếu ô **Bố cục, ánh sáng** đã có nội dung, và các ô còn lại phải viết bằng tiếng Anh. Storyboard được yêu cầu viết các ô gửi model bằng tiếng Anh.

**3. Dựng từ ảnh thật.** Trong **Sửa góc**, mục **Dựng từ ảnh thật** cho chọn một ảnh trong thư viện và một chuyển động (tiến gần chậm, lùi ra chậm, đứng yên, cuộn xuống, cuộn lên). Xưởng tự dựng clip từ chính ảnh đó bằng FFmpeg: không gọi model, không tốn phí, chữ và giao diện giữ nguyên từng điểm ảnh. Ảnh được đặt trọn trong khung, trên nền là chính ảnh đó làm mờ và tối; ảnh chụp cả trang dài hơn 1,25 lần chiều cao khung thì cuộn được. Dùng cho màn hình ứng dụng, phần mềm, trang web, tài liệu, hoặc khi hình phải đúng tuyệt đối như ảnh của khách. Khi khách trả lời phim có màn hình và đã gửi ảnh chụp, model lập storyboard được yêu cầu đặt sẵn các góc này; người dựng kiểm lại trước khi duyệt.

**4. Kiểm soát prompt.** Trước mỗi lượt gửi, Xưởng đối chiếu mô tả từng góc với câu trả lời của khách và thư viện ảnh. Kết quả hiện ở ba chỗ: mục **Kiểm soát prompt** của từng góc, hộp **Kiểm soát prompt trước khi gửi model** dưới dòng thời gian, và hộp dự toán trước khi gửi.

- **Chặn** (không gửi được nếu chưa sửa): khách không đồng ý dùng AI; nội dung liên quan sức khỏe hoặc an toàn mà chưa có tên người duyệt chuyên môn; góc có sản phẩm của khách mà chưa có ảnh đầu dựng từ ảnh thật, cũng không gửi ảnh thật làm ảnh tham chiếu cho Veo 3.1; khung đầu của góc có sản phẩm mà không kèm ảnh thật; mô tả hình có số điện thoại, địa chỉ web, email hoặc giá tiền; góc có người, có khuôn mặt hoặc để AI tạo người trái với lựa chọn của khách.
- **Lưu ý** (vẫn gửi được): chữ trong ngoặc kép hoặc yêu cầu vẽ chữ, logo; yêu cầu AI vẽ màn hình, giao diện; bàn phím, dây cáp, cổng cắm mà clip không bắt đầu từ ảnh đầu đã duyệt (kể cả khi gửi ảnh tham chiếu); góc bật gửi ảnh tham chiếu nhưng model, độ dài hoặc ảnh không hợp nên clip quay về cách tạo từ ảnh đầu; lời khẳng định (số 1, chứng nhận, bảo hành…) không có trong câu trả lời của khách; góc viết sơ sài; lời thoại quá dài so với số giây; hơn một chuyển động máy; tiếng Việt gửi cho Veo; thiếu bước hoặc sai thứ tự bước khách ghi; thiếu ảnh thật, thiếu ảnh chụp màn hình.
- **Vẫn gửi.** Khi lượt bị chặn, hộp dự toán có ô **Vẫn gửi dù kiểm soát prompt đang chặn** và ô lý do (ít nhất 8 ký tự). Lý do, thời điểm, góc và luật bị bỏ qua được lưu vào dự án và hiện trong hộp kiểm soát.

Các luật về câu chữ là luật theo từ khóa trong `workshop/control.py`, không phải máy hiểu nội dung: chúng bắt được cách viết đã từng sinh ra hình sai và bỏ sót cách viết khác. Người dựng vẫn cần đọc prompt, và mỗi take vẫn phải qua kiểm định sau khi tạo.

**5. Gửi ảnh thật làm ảnh tham chiếu (Veo 3.1, Veo 3.1 Fast).** Trong **Sửa góc**, mục **Ảnh tham chiếu cho Veo 3.1** (chỉ hiện khi thư viện có ảnh thật) có ô **Gửi ảnh thật đã đánh dấu ở trên làm ảnh tham chiếu khi tạo clip**. Khi bật và dùng được, clip của góc được gửi kèm chính ảnh thật của khách thay cho ảnh đầu, ảnh cuối, nên không cần tạo và duyệt khung đầu trước (bản nháp tự động cũng bỏ bước tạo ảnh đầu của góc đó).

- Chỉ dùng được khi dự án chọn Veo 3.1 hoặc Veo 3.1 Fast và góc dài đúng 8 giây. Tài liệu của Google ghi ảnh tham chiếu cho clip 8 giây của Veo 3.1; với bản Fast tài liệu không ghi độ dài, nên Xưởng cũng giữ 8 giây. Gemini Omni và Veo 3.1 Lite không được gửi ảnh tham chiếu.
- Chỉ ảnh loại **Ảnh thật của sản phẩm, địa điểm** hoặc **Đạo cụ** trong số ảnh đã đánh dấu ở **Ảnh kèm khi tạo khung đầu** được gửi, tối đa 3 ảnh, theo thứ tự gắn vào góc. Logo, ảnh phong cách, ảnh chụp màn hình và mọi loại ảnh khác không bao giờ được gửi. Google không cho gửi ảnh tham chiếu cùng ảnh đầu, ảnh cuối, nên khi lựa chọn này dùng được, ảnh đầu, ảnh cuối đã gán cho góc không được gửi.
- Ảnh gửi nguyên khung, không cắt theo tỉ lệ clip (sản phẩm phải còn đủ), thu nhỏ còn cạnh dài nhất 1.280 điểm ảnh.
- Model khác, góc dài khác 8 giây hoặc góc chưa đánh dấu ảnh thật: Xưởng tự quay về cách cũ (tạo khung đầu từ ảnh thật), mục **Kiểm soát prompt** hiện lưu ý nói lý do, và luật chặn góc chưa có ảnh đầu áp dụng như cũ.
- **Xem prompt**, hộp dự toán và khối thông tin của góc ghi ảnh nào được gửi và ghi rõ không gửi ảnh đầu. Dự toán tính như clip thường cùng model, cùng độ dài.
- Góc có bàn phím, dây cáp, cổng cắm vẫn nên đi đường ảnh đầu đã duyệt: ảnh tham chiếu giữ đúng sản phẩm, không giữ cách cắm hay cách cầm.
- Chưa xác nhận, vì chưa chạy trên Vertex thật: Veo 3.1 Fast có nhận độ dài khác 8 giây không; Vertex có tạo tiếng kèm ảnh tham chiếu không (Xưởng vẫn xin tiếng như clip thường; nếu Google từ chối, lượt tạo báo lỗi của Google); ảnh tham chiếu được lớn tới đâu; giá clip có ảnh tham chiếu có khác clip thường không.

## Kiểm định take, chữ ghép và mẫu dựng

- **Kiểm định take.** Hình đẹp chưa đủ để duyệt. Mỗi take được chấm năm mục, đạt hoặc không đạt: sản phẩm đúng mẫu, vật lý và chuyển động, không có chữ hay logo do AI vẽ, nhất quán với storyboard, đạt tiêu chí của góc. Người dựng chấm trong **Kiểm định**, hoặc bấm **AI soát take** để model lập storyboard xem ba khung hình của take (đầu, giữa, cuối) cạnh ảnh thật của khách; mục AI chưa chắc được để trống cho người dựng quyết định. Một mục không đạt là take không đạt, và **Xuất phim** dừng ở take đó trừ khi chọn **Vẫn xuất dù có take không đạt**.
- **Chữ ghép trên phim.** Mỗi dòng gắn với một góc quay và một vị trí (phía trên, giữa khung, phía dưới). Xưởng ghép chữ khi xuất bằng phông Inter của nhận diện, trong vùng mà nút bấm và chú thích của nền tảng không che. Viết `|` để xuống dòng, `^` ở đầu dòng cho dòng chữ nhỏ, `*từ*` để nhấn. Bỏ chọn ô chữ ghép trong hộp **Xuất phim** để lấy bản sạch không chữ.
- **Mẫu dựng.** Tám mẫu nhịp cắt đo từ các video quảng cáo mẫu: số góc, độ dài từng góc, cỡ cảnh và kiểu chuyển. Mẫu chỉ quy định nhịp; nội dung, thương hiệu và câu chữ là của phim. Chọn ở hộp **Mẫu dựng**: storyboard lập sau đó chia góc theo mẫu, và các góc đã có được đặt lại kiểu chuyển và độ dài. Cách đo từng mẫu ghi ở `docs/CONG_THUC_DUNG.md` trong thư mục gốc của kho mã.

## Xem và chỉnh phim Ariyana

**Ngọn Đèn Bên Sông Hoài** có sẵn 35 góc quay, 5 cảnh, kho ảnh tham chiếu, phụ đề và hai bản phim 3:44 / 4:11. Bấm một góc trong **Dòng thời gian** để xem clip, ảnh neo và tiêu chí kiểm. Chọn **Các take** để đổi clip đang dùng. Dấu ba chấm cạnh **Sửa góc** mở thao tác cắt đoạn, tách một take thành hai góc, đổi thứ tự và bỏ góc khỏi bản dựng.

**Chuyển vào góc** cho phép chọn cắt thẳng, hòa tan, qua màn đen, lóe trắng, trượt bốn hướng, quét trái phải, zoom vào, mở tròn, khép tròn, quét kim đồng hồ, nhòe ngang hoặc vỡ điểm ảnh. Mọi kiểu ngoài cắt thẳng đều chồng hình, rút ngắn tổng thời lượng đúng số khung hình chồng và chuyển tiếng gốc cùng lúc. Kiểm tra tại **Bản xuất** sau khi dựng thử.

Trong **Âm thanh**, nghe hoặc tải các tệp đã nhập. Chọn **Đặt vào phim** để thêm lớp nhạc, thoại hoặc tiếng động với mốc vào, mức tiếng, fade và lặp. **Thiết lập phối** có tùy chọn hạ nhạc khi lớp thoại phát và chuẩn hóa về −16 LUFS. Trong menu từng góc, **Mức tiếng gốc** chỉnh riêng take và **Tách tiếng take** đưa WAV vào thư viện. Dự án Ariyana kèm nguồn tiếng gõ và lời thoại để nghe thử hoặc đặt vào phim khi cần.

**Xuất phim** tạo MP4 H.264 720p 24 fps có âm thanh stereo. Có thể xuất hết dòng thời gian hoặc dừng ở một góc để tạo nhiều bản. Danh sách **Bản xuất** giữ từng phiên bản và cung cấp nút tải phim. Phụ đề và các lớp âm thanh rời theo mốc toàn phim. Hãy kiểm tra lại các mốc khi cắt, đổi thứ tự hoặc thêm chuyển cảnh.

## Phụ đề tự động

Mở dự án, bấm **Phụ đề tự động**, chọn **Tiếng Việt**, **Tiếng Anh** hoặc **Tiếng Nhật**, rồi bấm **Tạo phụ đề và xuất MP4**. Có thể dùng một bản đã xuất hoặc dòng thời gian có đủ take. Nếu đang xem một bản nguồn, hộp tạo phụ đề chọn sẵn bản đó khi mở.

Faster Whisper Small đọc âm thanh trên máy và tự nhận diện ngôn ngữ. Codex dùng phần chữ đã chép và thoại tham chiếu của dự án để rà lỗi nghe rõ ràng, dịch theo từng mốc khi cần và chọn các cụm đáng nhấn. FFmpeg đưa phụ đề lên hình, chuyển màu các cụm đã chọn và giữ tiếng nguồn. Ở **Bản xuất**, có thể xem MP4 hoặc tải SRT UTF-8 để chỉnh lại. Lượt mới dùng cùng nguồn sẽ tạo một phiên bản riêng.

Bản cài trên máy này đã có faster-whisper và mô hình Small. Lượt dịch và chọn cụm nhấn dùng phiên đăng nhập Codex Desktop. Khi nhập SRT có sẵn, chọn ngôn ngữ trong hộp nhập để MP4 và trình xem hiển thị đúng nhãn track.

## Tạo phim mới

- **Dùng Codex và Vertex**. Chọn **Tạo dự án**, nhập brief và bấm **Tạo và lập storyboard**. Nếu có DOCX, TXT hoặc ảnh mẫu, tạo dự án trước, nhập tệp rồi bấm **Lập storyboard với Codex**. Codex đọc tối đa 12 ảnh cùng hai tài liệu kịch bản gần nhất để chia cảnh, viết prompt và xác định các lỗi cần kiểm. Ảnh được xếp theo vai trò: ảnh thật của sản phẩm, địa điểm trước, rồi ảnh chụp màn hình, nhân vật và bối cảnh, ảnh phong cách sau cùng; logo không bao giờ được gửi.
- **Giữ nhất quán**. Trong **Sửa góc**, chọn ảnh đầu, ảnh cuối hoặc tối đa ba ảnh ở mục **Ảnh kèm khi tạo khung đầu** (ảnh thật của sản phẩm được giữ đúng hình dáng, màu, nhãn; ảnh phong cách chỉ để lấy ánh sáng và màu). Có thể tạo ảnh đầu bằng Nano Banana 2.1. Với Veo 3.1 hoặc Veo 3.1 Fast và góc dài 8 giây, có thể bật **Gửi ảnh thật đã đánh dấu ở trên làm ảnh tham chiếu khi tạo clip**: clip nhận thẳng ảnh thật thay cho ảnh đầu (xem mục 5 của *Phim của khách: ảnh thật, prompt hình ảnh…*). Góc cần giống ảnh tuyệt đối (màn hình ứng dụng, tài liệu) thì chọn **Dựng từ ảnh thật**: Xưởng dựng clip từ chính ảnh đó, không gọi model. Ảnh nhận về sẽ hiện ở thư viện và được gán cho góc đó.
- **Tạo chuyển động**. Duyệt storyboard. Chọn tạo một clip, các góc còn thiếu hoặc **Tạo bản nháp tự động**. Bản nháp giữ take đã chọn, tạo ảnh đầu cho các góc thiếu có ảnh kèm (trừ góc gửi ảnh thật làm ảnh tham chiếu cho Veo 3.1), tạo các clip còn thiếu, rồi xuất MP4. Bạn vẫn có thể duyệt và thay từng take để làm bản cuối.
- **Dùng video có sẵn**. Chọn nguồn **Dựng từ video có sẵn**. Nhập clip, đổi thứ tự và xuất. Nếu cần, nhập thêm nhạc nền hoặc phụ đề SRT UTF-8.

## Kết nối Vertex AI

Mở **Kết nối và cài đặt**, nhập Google Cloud Project ID và đường dẫn Service Account JSON. Khi dùng Google Application Default Credentials, để trống đường dẫn. Ứng dụng lưu đường dẫn trên máy, còn tệp khoá nằm nguyên chỗ cũ. **Lưu và kiểm tra** gọi `countTokens` để kiểm tra kết nối.

Luồng tạo gồm Gemini Omni 1.2 Flash, Veo 3.1 Fast, Veo 3.1 và Nano Banana 2.1. Hộp xác nhận hiển thị dự toán đầu ra. Google Cloud tính chi phí và áp dụng tín dụng theo Cloud Billing của dự án. Nếu đã có mã tác vụ, **Lấy kết quả** tiếp tục từ lượt cũ.

## Dùng bộ skill OpenMontage

Mở **Pipeline & Skills** để chọn từ 13 pipeline, tra 299 mục hướng dẫn trong mã nguồn và xem các công cụ đã đăng ký. Danh mục gồm công cụ gốc OpenMontage và hai công cụ Vertex bổ sung của Xưởng Dựng. Các nút **Mở skill**, **Xem pipeline** và **Chi tiết** lần lượt mở tài liệu gốc, các bước duyệt và tham số của công cụ. Có thể tìm theo tên, đường dẫn tài liệu hoặc nhóm công việc.

- **Agent sản xuất**. Mở một dự án có sẵn hoặc chọn pipeline và tạo dự án mới. Nhập tư liệu, chọn **ChatGPT · Codex**, **Claude** hoặc **Gemini · Vertex AI**, rồi gửi prompt. Lịch sử hiển thị Agent đã xử lý từng lượt. Agent được báo khung hình của dự án (9:16 hoặc 16:9); công cụ nào không được chỉ định khung thì dùng khung dự án, và `video_compose` dựng dự án dọc ở 1080×1920 thay cho mặc định ngang. Lượt tốn tiền chỉ chạy khi bạn bấm **Xác nhận & chạy** trong **Lượt công cụ → Biên nhận**; gõ "xác nhận" trong chat không chạy được lượt nào, và Agent được dặn phải nói rõ điều đó. Trong dự án pipeline, Agent đọc hướng dẫn, lưu checkpoint và hiện nút **Duyệt** khi đến bước cần quyết định của bạn.
- **Chạy một công cụ**. Mở dự án, chọn **Pipeline & Skills → Công cụ**, rồi mở **Chi tiết**. Điền JSON theo các tham số được liệt kê. Chép đường dẫn từ **Đường dẫn trong dự án**. Ví dụ `video_trimmer` nhận `operation` là `cut`, một `input_path` trỏ tới take, `start_seconds`, `end_seconds` và `output_path` như `renders/doan-thu.mp4`. Bấm **Chuẩn bị chạy**, xem dự toán nếu có rồi chạy từ biên nhận.
- **Xem và đưa kết quả vào phim**. Vào **Lượt công cụ → Biên nhận** để xem trạng thái, mở hoặc tải tệp. Chọn **Dùng trong dự án** cho tệp tương thích và chọn vai trò video, ảnh, thoại, nhạc, tiếng động hoặc phụ đề. Pipeline cũng liệt kê bản render trong **Codex sản xuất**. Phim mà một lượt công cụ lưu vào `renders/` tự hiện trong **Bản xuất** với nhãn "Agent" và xem được ở **Cả phim**; nhãn ghi "lệch khung" kèm kích thước khi phim không đúng khung hình dự án.
- **Thiết lập nhà cung cấp**. Tab **Công cụ** kiểm tra điều kiện chạy của từng mục. Tab **Nhà cung cấp** lưu cấu hình API trên máy, còn Vertex dùng trang **Kết nối và cài đặt**. Lượt gửi tới dịch vụ ngoài cần được xác nhận trên biên nhận. Một số công cụ cần tài khoản riêng, GPU hoặc phần mềm bổ sung. Xem **Điều kiện và cách thiết lập** của công cụ cần dùng.

FFmpeg, Remotion và HyperFrames dùng bộ chạy đã chuẩn bị trên máy này. Remotion và HyperFrames cần Node.js. HyperFrames dùng trình duyệt Chromium đã tải cho lượt render trên máy. Lệnh **Kiểm tra lại** trong tab **Công cụ** đọc tình trạng của bản cài sau khi cập nhật runtime hoặc kết nối.

## Kết nối Agent và nhà cung cấp media

Mỗi lượt chat chỉ dùng Agent đang chọn và kiểm tra kết nối của Agent đó. **ChatGPT · Codex** dùng phiên Codex trên máy. Với **Claude**, bấm **Nhập API key Anthropic** để kiểm tra và lưu key trên máy. Lượt chat dùng model Claude mà key truy cập được và tính phí theo Anthropic Console. Bạn cũng có thể dùng phiên đã đăng nhập Claude Code.

Với **Gemini · Vertex AI**, dùng Project ID và Service Account JSON trong **Cấu hình Vertex**. Chọn model trong **Model Gemini** rồi gửi prompt. Có Gemini 3.5 Flash, 3.5 Flash-Lite, 3.8 Flash, 4 Hydrogen và 4 Neon. **Kiểm tra kết nối** kiểm tra chính model đang chọn. Dự án ghi nhớ model sau khi bạn gửi. Lượt chat Gemini dùng hạn mức token của dự án Cloud.

Ba Agent dùng cùng công cụ dự án. **Công cụ** có `workshop_vertex_video` cho Gemini Omni 1.2 Flash và Veo 3.1, `workshop_vertex_image` cho Nano Banana 2.1, cùng `gemini_tts` cho Gemini 3.8 Flash TTS. Các nhà cung cấp khác giữ cấu hình riêng trong **Nhà cung cấp**. Khi Agent chuẩn bị tạo media trên dịch vụ ngoài, mở **Lượt công cụ → Biên nhận** để xem tham số và xác nhận. Khi có kết quả, Agent có thể đưa tệp vào dự án từ biên nhận hoàn tất. Nếu lượt video đã có mã Vertex và xử lý gián đoạn, nút **Lấy kết quả Vertex** dùng lại mã đó.

## Mã nguồn

Ứng dụng dựa trên [OpenMontage](https://github.com/calesthio/OpenMontage). Backlot đọc `scene_plan.json`, `asset_manifest.json` và `edit_decisions.json`. Bộ dựng dùng `VideoStitch` và `AudioMixer` của OpenMontage cùng FFmpeg. Codex dùng hướng dẫn Cinematic Edit Director và Sound Design khi lập storyboard. Mã nguồn của phần giao diện, kết nối và trình khởi động nằm trong `workshop/`. Xem [giấy phép AGPL-3.0](LICENSE) cùng giấy phép Python và FFmpeg dưới `.runtime/`.

Chạy từ mã nguồn với Python 3.11 trở lên, FFmpeg và FFprobe trong `PATH`. Kiểm thử phần thương hiệu, logo, nhạc, đề bài sản xuất và nguyên tắc theo nơi đăng bằng `python -m pytest tests/workshop -q`. Cài `pip install -r workshop/requirements.txt`, sau đó chạy `python -m workshop serve --port 8767` và mở `http://127.0.0.1:8767/workshop`. Với Node.js và npm, cài Remotion từ lockfile bằng `npm ci --prefix remotion-composer` và cài HyperFrames bằng `npm install --no-save hyperframes@0.10.4` trong thư mục gốc. Các gói FFmpeg đi kèm là [FFmpeg 9.1 Essentials cho Windows](https://www.gyan.dev/ffmpeg/builds/), với [mã nguồn FFmpeg](https://github.com/FFmpeg/FFmpeg).

Xưởng cần **FFmpeg 7 trở lên** (viết và kiểm với 9.1): bước ghép chuyển cảnh dùng tuỳ chọn `-/filter_complex`, FFmpeg 6 của Ubuntu 24.04 báo `Unrecognized option '/filter_complex'`. Trên máy chủ Linux, đặt `ffmpeg` và `ffprobe` bản 9.1 (bản tĩnh `linux64-gpl` của [FFmpeg-Builds](https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases)) vào `.runtime/ffmpeg-9.1-essentials_build/bin/`; Xưởng ưu tiên thư mục này trước FFmpeg của hệ thống.
