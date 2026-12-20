# Dữ liệu đo hệ thống trên Raspberry Pi 4

Hai tệp công khai được tạo từ CSV và LOG gốc gồm 200 lượt thử của 20 người đã đăng ký. Chúng giữ nguyên số đo, điều kiện, kết quả nhận diện và thứ tự lượt thử; tên, MSSV, thời điểm cụ thể, định danh thiết bị và đường dẫn nguồn được loại bỏ. Nhãn sinh viên được thay bằng mã ngẫu nhiên nhất quán giữa hai tệp; mã phiên và mã lượt thử được thay bằng nhãn không chứa thông tin định danh. Tệp LOG công khai giữ nguyên các giá trị đo có trong LOG gốc. CSV giữ thêm tên mô hình, SHA-256 và phương pháp tiền xử lý.

Đây là bản đã giả danh hóa từ dữ liệu đo gốc, không phải phép đo mới. 200 lượt được đối chiếu giữa hai nguồn theo mã lượt thử trước khi đổi nhãn. Kết quả: 190 đúng, 10 không nhận diện, 0 nhận nhầm. Bản gốc có thông tin cá nhân được lưu riêng, chỉ chia sẻ với người có quyền truy cập.
