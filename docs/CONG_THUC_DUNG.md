# Công thức dựng học từ video mẫu

Tài liệu này ghi cách đọc 10 video quảng cáo mẫu và những gì đưa vào Xưởng dựng phim. Một công thức dựng là **nhịp**, không
phải nội dung: thứ tự các góc, việc của từng góc (mở đầu, sản phẩm, chi tiết, người, hình chốt), góc đứng bao lâu trên màn hình
và nối với góc trước bằng gì. Kho mã không lưu khung hình, thương hiệu, nhạc hay câu chữ nào của video mẫu.

Mã nguồn: [`OpenMontage/workshop/recipes.py`](../OpenMontage/workshop/recipes.py). Kiểm thử:
[`OpenMontage/tests/workshop/test_craft.py`](../OpenMontage/tests/workshop/test_craft.py).

## 1. Cách đọc một video mẫu

1. **Điểm cắt:** FFmpeg chấm điểm đổi cảnh (`scene_score`) từng khung hình; các điểm vượt ngưỡng được dò lại bằng bảng khung
   hình có ghi giờ, để loại chỗ chỉ đổi ánh sáng hoặc chữ chạy.
2. **Độ dài và việc của từng góc:** đo từ điểm cắt, rồi ghi cỡ cảnh (toàn, trung, cận, đặc tả) và việc của góc.
3. **Nhịp nhạc:** tách âm thanh, tìm điểm khởi âm, ước lượng nhịp mỗi phút; đếm điểm cắt rơi đúng phách (lệch tối đa 0,12 giây).
4. **Chuyển cảnh, chữ, logo:** cắt thẳng, chồng mờ, loé trắng, trượt, qua đen; chữ nằm ở phần nào của khung; logo ở góc nào,
   từ góc thứ mấy; có màn kết không.
5. **Rút công thức:** giữ số đo, bỏ nội dung. Mỗi công thức ghi hợp với loại sản phẩm nào, khung hình, nhịp, danh sách góc,
   quy tắc và một đoạn chỉ dẫn tiếng Anh cho model lập storyboard.

## 2. Tám công thức tự động

| Công thức | Hợp với | Khung | Nhịp | Góc | Độ dài | Góc trung vị | Nối cảnh |
|---|---|:---:|:---:|:---:|:---:|:---:|---|
| Cận cảnh sang trọng | Mỹ phẩm, nước hoa, trang sức, đồng hồ, đồ da | 9:16 | 113 | 11 | 15,0 s | 1,30 s | Cắt thẳng, một chồng mờ |
| Người mẫu xen sản phẩm | Làm đẹp, thời trang, phụ kiện có người mẫu | 9:16 | 113 | 17 | 15,0 s | 0,72 s | Cắt thẳng, một cảnh chớp |
| Thực đơn cắt khớp | Đồ ăn, đồ uống, dòng sản phẩm nhiều mẫu | 9:16 | 110 | 6 | 11,8 s | 1,93 s | Cắt khớp vị trí |
| Ánh sáng mềm | Nước hoa, chăm sóc da, quà tặng | 9:16 | 77 | 6 | 19,0 s | 3,20 s | Loé trắng, trượt sáng |
| Động lực | Đồ uống, đồ ăn nhanh, sản phẩm cần năng lượng | 9:16 | 120 | 9 | 15,8 s | 1,60 s | Cắt thẳng, hai cảnh chớp |
| Phim ra mắt bộ sưu tập | Ra mắt sản phẩm, bộ sưu tập, thiết bị | 16:9 | 81 | 18 | 29,2 s | 2,23 s | Cắt thẳng, chồng mờ |
| Quay thật kèm thông tin | Chăm sóc cá nhân, thực phẩm chức năng, đồ gia dụng | 9:16 | 138 | 12 | 19,0 s | 0,95 s | Loé trắng |
| Câu chuyện tông ấm | Sản phẩm thiên nhiên, thủ công, quà tặng, thực phẩm | 9:16 | 72 | 9 | 13,1 s | 1,20 s | Cắt thẳng |

Nhịp tính bằng phách mỗi phút. "Phim ra mắt bộ sưu tập" được rút gọn từ một video mẫu dài khoảng 39 giây.

**Điểm chính của từng công thức:**

- **Cận cảnh sang trọng:** mở bằng dấu ấn thương hiệu (chất liệu đã chuyển động ngay khung đầu); chi tiết ngắn 0,6 đến 0,8 giây
  xen cận sản phẩm 1,5 đến 2 giây; một cảnh chất liệu dài nhất, máy đẩy vào, làm điểm nhấn giữa phim; ánh sáng thấp, một bảng
  màu; hình chốt giữa khung đứng yên nửa giây cuối.
- **Người mẫu xen sản phẩm:** đổi cỡ cảnh ở mọi điểm cắt (cận mặt, sản phẩm trên tay, toàn thân, đặc tả), không để hai góc cùng
  cỡ cảnh đứng cạnh nhau; một cảnh chớp 4 khung hình; khoảng một nửa số điểm cắt rơi đúng phách.
- **Thực đơn cắt khớp:** máy đứng yên, cùng bối cảnh, ánh sáng; chỉ món và đạo cụ thay đổi; mỗi món 1,5 đến 2 giây, món cuối giữ
  lâu hơn; tên món là chữ ghép ở phần trên.
- **Ánh sáng mềm:** nhịp chậm, mỗi góc 2,5 đến 3,5 giây, nối bằng quầng sáng khoảng 0,4 giây; nền sáng, bóng mềm, một điểm nhấn màu.
- **Động lực:** mở bằng cú đẩy máy vào dàn sản phẩm; hai cảnh chớp ngay trước cảnh sản phẩm xoay dài gần 5 giây làm điểm nghỉ;
  logo giữa phía dưới, trên vùng chú thích của nền tảng.
- **Phim ra mắt bộ sưu tập:** nền đen; một cảnh hé lộ, sáu cảnh chớp 0,16 đến 0,33 giây, mở hộp; mỗi mẫu một cặp: bàn xoay kèm
  tên (chữ ghép góc dưới trái) rồi cảnh dùng thật, mỗi cảnh 2,25 giây; kết bằng tất cả các mẫu.
- **Quay thật kèm thông tin:** hai góc cận nhãn giữ 3 đến 4,5 giây làm nền cho chữ ghép (con số nổi bật, danh sách công dụng);
  ba bước dùng cắt nhanh 0,6 đến 0,9 giây; khoảng ba phần tư số điểm cắt đúng phách; góc cuối quay về bối cảnh mở đầu để video
  lặp mượt.
- **Câu chuyện tông ấm:** sản phẩm trong nắng, khoảnh khắc con người, cận nguyên liệu; cao trào là cảnh dài nhất (2,7 giây),
  máy đẩy chậm, có tia sáng; ba cảnh cuối dưới 1 giây, mỗi cảnh một bối cảnh.

**Cách Xưởng dùng một công thức:**

- **Khi lập storyboard:** model lập đúng một góc cho mỗi ô của công thức và ghi `cutSeconds`, phần của clip được giữ trong bản
  dựng. Model video tạo clip từ 3 đến 8 giây trở lên, còn các phim mẫu giữ một góc 1 đến 2 giây, nên clip luôn dài hơn đoạn cắt.
- **Khi dựng:** áp công thức cho các góc có sẵn (ví dụ cảnh quay thật) để đặt độ dài và chuyển cảnh.
- **Giãn theo độ dài phim:** công thức co giãn theo thời lượng khách chọn nhưng cảnh chớp (ngắn hơn 0,34 giây) giữ nguyên độ dài,
  và không ô nào bị giãn xuống dưới 0,4 giây. Độ dài tính tròn theo khung hình (24 khung hình mỗi giây).

## 3. Hai công thức làm tay

Hai video mẫu có kỹ thuật chưa tự động được. Người dựng làm theo các bước dưới đây trên phần mềm dựng.

**Món ăn bật ra khỏi khung (khoảng 3 giây mỗi món):**

1. Dừng ở khung hình đẹp nhất của món, nhân đôi khung đó lên lớp trên.
2. Tách món khỏi nền, thêm viền trắng.
3. Đặt khóa chuyển động: phóng to và dịch lên; làm mờ lớp nền phía sau.
4. Tên món là chữ có kiểu riêng, thêm hiệu ứng âm thanh lúc món bật ra.

**Quảng cáo dịch vụ địa phương có giọng đọc (khoảng 75 giây, 24 góc, nhịp 121):**

1. 3 giây đầu là câu tiêu đề gây chú ý.
2. Cảnh minh họa cắt theo từng cụm lời của giọng đọc.
3. Phụ đề hai dòng, từ khóa tô màu, hiện theo lời đọc.
4. Có đoạn chia ba ô hình cùng lúc; bảng giá hiện từng dòng.
5. 3 giây cuối là lời kêu gọi liên hệ.

## 4. Quy tắc chung rút ra từ cả 10 video

- **Mở đầu trong 1 đến 3 giây đầu**, có chuyển động ngay khung đầu.
- **Đổi cỡ cảnh ở mỗi điểm cắt**; không để hai góc cùng cỡ cảnh đứng cạnh nhau.
- **Cắt đúng phách**: điểm cắt lệch phách tối đa 0,12 giây, hai điểm cắt cách nhau ít nhất 0,4 giây.
- **Cảnh chớp 0,16 giây** (4 khung hình) tạo cú giật nhịp, đặt ngay trước cảnh dài.
- **Một cảnh sản phẩm giữ lâu** làm điểm nghỉ hoặc cao trào.
- **Màn kết** có logo, chữ hiện lần lượt.
- **Một bảng màu, một thiết kế sản phẩm** suốt phim.
- **Chữ không bao giờ do model video vẽ**: tên món, con số, giá, logo đều là chữ ghép ở bước xuất phim.
- **Vùng an toàn cho chữ:** trên khung dọc, chữ ghép nằm từ khoảng 12% chiều cao (dòng trên) tới 76% chiều cao (đáy dòng dưới)
  và rộng tối đa 80% khung, chừa phần trên và phần dưới cho thanh tiêu đề, chú thích, nút của ứng dụng. Đây là số Xưởng tự chọn
  cho an toàn, vì các nền tảng không công bố lề cố định.
