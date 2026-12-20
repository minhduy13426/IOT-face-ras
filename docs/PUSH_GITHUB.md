# Cập nhật repository GitHub hiện có

Giữ riêng thư mục dự án đang chạy. Giải nén bản mới vào `D:\FaceDF_Latest`. Dùng một clone mới, sạch của repository để giữ lịch sử Git.

```powershell
cd D:\
git clone https://github.com/minhduy13426/IOT-face-ras.git FaceDF_GitHub_Update
cd FaceDF_GitHub_Update
git switch main
git status --short
```

Chỉ khi clone sạch và đã xác nhận muốn thay thế toàn bộ cây mã nguồn hiện hành bằng bản mới (không sửa lịch sử), chạy:

```powershell
git rm -r -- .
robocopy D:\FaceDF_Latest D:\FaceDF_GitHub_Update /E /XD .git
python tools/check_package.py
git add -A
git diff --cached --name-status
git diff --cached --stat
```

Kiểm tra diff trước khi commit; chỉ đưa các file mã nguồn, cấu hình mẫu, mô hình được phép phân phối và kết quả đã giả danh hóa lên GitHub. Không commit ảnh sinh viên, CSV/LOG gốc, khóa, database thật, ZIP hoặc thông tin đăng nhập. Việc bỏ ảnh trong commit mới không gỡ ảnh từ lịch sử commit cũ.

Nếu các kiểm tra đều thành công và quyền phân phối đã được xác nhận:

```powershell
git commit -m "feat: update FaceDF edge AI and benchmark results"
git push origin main
```

Không force push. Kiểm tra lại repository trên GitHub sau khi cập nhật.
