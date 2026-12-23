# Oral defense | Hỏi đáp bảo vệ

Use one trial directory per answer. Show the raw record, explain the kernel mechanism, then state one limit. Each person should practice the live demonstration.

### 1. What is virtual memory? / Bộ nhớ ảo là gì?
EN — Each worker addresses a private range of virtual pages. Linux maps those pages to frames and can temporarily store their contents in swap.

VI — Mỗi worker dùng một không gian địa chỉ ảo riêng. Linux ánh xạ các trang vào khung RAM và có thể tạm lưu nội dung trong swap.

### 2. How does physical memory differ? / Bộ nhớ vật lý khác thế nào?
EN — Physical RAM holds resident pages. A 64 MiB group limit bounds memory charges including overhead. It does not reserve 64 MiB of dedicated frames.

VI — RAM chứa các trang đang thường trú. Giới hạn 64 MiB tính cả chi phí phụ, không dành riêng từng ấy khung cho nhóm.

### 3. Why page alignment? / Tại sao căn theo trang?
EN — posix_memalign aligns the buffer. Multiplying the page index by the 4096-byte page size selects one byte on each chosen page.

VI — posix_memalign căn đầu vùng nhớ theo trang. Nhân chỉ số trang với 4096 byte để chọn một byte trên trang cần truy cập.

### 4. Where does demand paging appear? / Cấp trang theo nhu cầu xuất hiện ở đâu?
EN — The first write to a fresh anonymous page generally requires a private frame. Compare initialization and timed getrusage counts in service.log.

VI — Lần ghi đầu vào trang ẩn danh thường cần khung riêng. So sánh bộ đếm getrusage lúc khởi tạo và khi đo trong service.log.

### 5. What is a minor fault? / Lỗi trang nhỏ là gì?
EN — The kernel resolves the fault without reading the page from storage. Initial zero-filled pages are a common example.

VI — Kernel xử lý được mà không đọc trang từ thiết bị lưu trữ. Trang mới được cấp và điền số không là ví dụ thường gặp.

### 6. What does a major fault show? / Major fault cho biết gì?
EN — Servicing the fault required I/O. Check anonymous refaults and swap activity before attributing it to swapping.

VI — Xử lý lỗi cần I/O. Cần đối chiếu số trang ẩn danh phải nạp lại và lưu lượng swap trước khi quy nguyên nhân cho swap.

### 7. What is the working set? / Tập làm việc là gì?
EN — It is the set of pages recently referenced over a chosen window. Our configured range bounds potential references. Actual coverage depends on time and locality.

VI — Đó là tập trang được tham chiếu gần đây trong một khoảng thời gian. Phạm vi cấu hình chỉ là giới hạn trên, số trang thực sự chạm tới còn tùy thời gian và tính cục bộ.

### 8. How can high RSS be healthy? / Vì sao RSS cao vẫn có thể bình thường?
EN — B touches 54 MiB at startup, then repeatedly uses 8 MiB. The active subset can stay resident. Check B-1/samples.csv.

VI — B chạm 54 MiB khi khởi tạo rồi chỉ dùng lặp lại 8 MiB. Phần hoạt động có thể nằm trong RAM. Xem B-1/samples.csv.

### 9. What is locality? / Tính cục bộ là gì?
EN — Temporal locality means reusing pages soon. Spatial locality means visiting nearby addresses. The hot mode directs 90% of choices into the first tenth, with the remainder sampling the full range.

VI — Cục bộ thời gian là sớm dùng lại trang, cục bộ không gian là truy cập địa chỉ gần nhau. Chế độ hot dành 90% lượt chọn cho một phần mười đầu, số còn lại chọn trên toàn vùng.

### 10. Does stride eight skip seven pages forever? / Stride tám có bỏ hẳn bảy trang không?
EN — No. After a sweep the worker advances its offset modulo stride, visiting other residue classes over later sweeps.

VI — Không. Sau mỗi lượt quét, worker tăng độ lệch theo modulo stride, nên các lượt tiếp theo đi qua các nhóm trang khác.

### 11. Who chooses victims? / Ai chọn trang bị thay thế?
EN — Linux reclaim chooses pages. We change demand and the group budget. We infer replacement from pgsteal and subsequent refaults.

VI — Linux chọn trang thu hồi. Chương trình điều chỉnh nhu cầu và hạn mức nhóm. Chúng ta suy ra thay thế qua pgsteal và lần nạp lại sau đó.

### 12. Why can 64 MiB already cause pressure? / Vì sao 64 MiB đã có thể gây áp lực?
EN — The controller, page tables, executable and other charges share the limit. The nominal buffer therefore competes for fewer usable frames.

VI — Controller, bảng trang, mã thực thi và các chi phí khác cùng dùng hạn mức. Số khung thực dành cho vùng dữ liệu vì thế thấp hơn.

### 13. What is thrashing? / Thrashing là gì?
EN — Useful progress collapses because the system repeatedly evicts and retrieves pages needed again soon. Cite C's fault rate, repeated swap traffic and throughput together.

VI — Hiệu suất công việc sụt mạnh vì hệ thống liên tục đẩy ra rồi nạp lại trang sắp cần dùng. Cần dẫn đồng thời lỗi trang, lưu lượng swap lặp lại và tốc độ ở C.

### 14. How does swap differ from swap traffic? / Dung lượng swap khác lưu lượng swap thế nào?
EN — memory.swap.current measures occupied bytes. Differences in VM pswpin and pswpout count pages transferred during an interval.

VI — memory.swap.current đo số byte đang chiếm. Chênh lệch pswpin và pswpout của VM đếm số trang chuyển trong khoảng lấy mẫu.

### 15. Why can CPU use fall? / Vì sao mức sử dụng CPU có thể giảm?
EN — A worker waiting on a page may sleep. Another task may run instead, so host busy time need not track application throughput.

VI — Worker chờ trang có thể ngủ. Tác vụ khác có thể chạy thay, nên mức bận của CPU toàn máy không nhất thiết đi cùng thông lượng ứng dụng.

### 16. How does multiprogramming matter? / Đa chương trình ảnh hưởng thế nào?
EN — E1, E2 and E4 request 20, 40 and 80 MiB in aggregate. More workers can hide stalls or create new competition for frames and the shared CPU quota.

VI — E1, E2, E4 lần lượt yêu cầu tổng 20, 40 và 80 MiB. Thêm worker có thể che thời gian chờ hoặc tạo cạnh tranh mới về khung trang và hạn mức CPU.

### 17. Why fork? / Tại sao dùng fork?
EN — The controller creates separate children that inherit the service cgroup. It tracks their PIDs before waiting for exits.

VI — Controller tạo các tiến trình con cùng kế thừa cgroup của dịch vụ. Nó ghi nhận PID để chờ và thu hồi từng con.

### 18. Why execl? / Vì sao dùng execl?
EN — It replaces the child image with the worker, preserving its PID. Each worker then creates its own allocation.

VI — execl thay ảnh chương trình con bằng worker và giữ PID. Sau đó mỗi worker tự cấp phát vùng nhớ.

### 19. What does waitpid prevent? / waitpid ngăn vấn đề gì?
EN — A terminated child retains exit information until collected. The controller polls any child and reaps remaining children on failure.

VI — Tiến trình con đã thoát còn giữ trạng thái cho đến khi được thu hồi. Controller kiểm tra mọi tiến trình con và thu hồi các tiến trình còn lại khi có lỗi.

### 20. What if the controller dies? / Nếu controller chết thì sao?
EN — Each child registers a parent-death signal and rechecks its parent. The transient unit supplies a separate deadline and group cleanup.

VI — Mỗi con đăng ký tín hiệu khi cha chết rồi kiểm tra lại PID cha. Unit tạm thời còn có thời hạn riêng và dọn cả nhóm.

### 21. Why both RLIMIT_AS and cgroups? / Vì sao cần cả RLIMIT_AS và cgroup?
EN — RLIMIT_AS bounds virtual address space per child. The cgroup limits aggregate memory, swap, tasks and CPU. They cover different resources.

VI — RLIMIT_AS giới hạn địa chỉ ảo từng con. Cgroup chặn tổng bộ nhớ, swap, số tác vụ và CPU. Hai cơ chế quản lý các phạm vi khác nhau.

### 22. Why use procfs? / Vì sao dùng procfs?
EN — It exposes kernel counters without instrumenting the kernel. Reads occur at slightly different instants and a PID can disappear mid-sample.

VI — procfs cung cấp bộ đếm mà không sửa kernel. Các lần đọc lệch thời điểm và một PID có thể biến mất ngay trong lần lấy mẫu.

### 23. How do you calculate rates? / Tính tốc độ thế nào?
EN — Subtract adjacent counter values and divide by measured monotonic seconds. Missing or decreasing counters yield blank rates.

VI — Lấy hiệu hai số đếm liên tiếp chia cho thời gian thực đo bằng đồng hồ đơn điệu. Thiếu số liệu hoặc bộ đếm giảm thì để trống tốc độ.

### 24. What does PSI measure? / PSI đo gì?
EN — Memory some counts time with at least one stalled task. Full counts time when all non-idle tasks in scope are stalled. Divide microsecond differences by interval microseconds.

VI — Some tính thời gian có ít nhất một tác vụ bị chặn vì bộ nhớ. Full đòi hỏi mọi tác vụ không nhàn rỗi trong phạm vi đều bị chặn. Chia chênh lệch micro giây cho độ dài khoảng đo cùng đơn vị.

### 25. Why did the pilot miss C? / Vì sao đợt thí điểm bỏ sót C?
EN — Memory PSI often fell below 10% while anonymous refaults persisted. The revised rule accepts either signal with major faults and reduced throughput.

VI — PSI bộ nhớ thường dưới 10% trong khi trang ẩn danh liên tục phải nạp lại. Quy tắc mới chấp nhận một trong hai tín hiệu kèm major fault và giảm thông lượng.

### 26. How are thresholds chosen? / Chọn ngưỡng thế nào?
EN — Calibration measures random throughput separately. The low-progress cutoff is one quarter of the median. The pilot informs the refault threshold. Keep evaluation trials separate.

VI — Đo riêng tốc độ truy cập ngẫu nhiên để hiệu chuẩn. Ngưỡng tiến độ thấp bằng một phần tư trung vị. Ngưỡng nạp lại dựa vào thí điểm, tách khỏi lượt đánh giá.

### 27. What counts as a false positive? / Dương tính giả là gì?
EN — A negative trial such as B ever enters THRASHING. WARNING alone does not count. A positive trial with no confirmed alarm is a false negative.

VI — Một lượt âm như B chuyển sang THRASHING là dương tính giả. Chỉ WARNING chưa tính. Lượt dương không được xác nhận là âm tính giả.

### 28. Why wait for two samples? / Vì sao phải đợi hai mẫu?
EN — Confirmation rejects isolated spikes. It delays intervention and can miss short episodes. Sampling alignment also shifts the reported delay.

VI — Xác nhận hai mẫu loại bỏ đột biến ngắn, nhưng làm chậm can thiệp và có thể bỏ sót đợt ngắn. Vị trí mốc lấy mẫu cũng ảnh hưởng độ trễ.

### 29. Why avoid suspending workers? / Tại sao không tạm dừng worker?
EN — A stopped worker may keep resident pages. Reducing the address range keeps every worker making progress, although it changes the task.

VI — Worker bị dừng vẫn có thể giữ trang thường trú. Thu hẹp phạm vi địa chỉ cho phép mọi worker tiến lên nhưng làm thay đổi công việc.

### 30. How is normal operation restored? / Khôi phục thế nào?
EN — Two quiet intervals clear the alarm. After at least four seconds under the cap, the policy removes its flag. A three-second cooldown limits immediate reapplication.

VI — Hai khoảng yên liên tiếp xóa báo động. Sau ít nhất bốn giây giới hạn, chính sách xóa tệp cờ. Ba giây chờ giúp tránh bật lại quá nhanh.

### 31. Why can pressure return? / Vì sao áp lực quay lại?
EN — Restoring the full random range can recreate excess demand. Compare C_defense with D_defense, where the natural final phase uses a smaller range.

VI — Khôi phục toàn bộ vùng ngẫu nhiên có thể tạo lại nhu cầu quá mức. So sánh C_defense với D_defense, nơi pha cuối tự chuyển sang vùng nhỏ.

### 32. Are the seeds sufficient for repeatability? / Seed có đủ để tái lập không?
EN — Each worker uses 42 plus its index. Scheduling, disk queues, background reclaim and VM CPU sharing still vary across runs.

VI — Mỗi worker lấy 42 cộng chỉ số của mình. Lập lịch, hàng đợi đĩa, thu hồi nền và chia sẻ CPU của VM vẫn biến động.

### 33. Is the throughput gain equivalent work? / Thông lượng tăng có đồng nghĩa làm cùng lượng công việc không?
EN — No. Each operation still changes a byte, but the defended range is smaller. Report reduced coverage and faults together with speed.

VI — Không. Mỗi thao tác vẫn thay đổi một byte nhưng vùng truy cập bị thu hẹp. Phải trình bày cả độ bao phủ, lỗi trang và tốc độ.

### 34. What exactly is timed? / Đo độ trễ của cái gì?
EN — A reported batch covers 128 accesses. Roughly every 100 ms the worker records its latest batch. This samples batches and can overrepresent long waits.

VI — Mỗi lô gồm 128 lần truy cập. Khoảng 100 ms worker ghi lô vừa hoàn tất. Đây là lấy mẫu và có thể ghi nhận nhiều hơn các lô chờ lâu.

### 35. Where is the user/kernel boundary? / Ranh giới user và kernel ở đâu?
EN — User space chooses addresses, samples counters and requests limits. Linux schedules tasks, resolves faults, chooses victims and enforces the cgroup.

VI — Không gian người dùng chọn địa chỉ, lấy mẫu và yêu cầu hạn mức. Linux lập lịch, xử lý lỗi trang, chọn trang thu hồi và thực thi cgroup.

### 36. What is still unproven? / Điều gì chưa được chứng minh?
EN — A fresh directory rebuild cannot certify a newly installed VM. Three short repeats on one shared machine also cannot establish universal thresholds or general speedups.

VI — Dựng lại trong thư mục trống chưa chứng minh được trên VM mới cài. Ba lượt ngắn ở một máy dùng chung cũng chưa đủ để khẳng định ngưỡng hoặc mức tăng tốc phổ quát.

