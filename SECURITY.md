# Security Policy

## Reporting a vulnerability

Please report vulnerabilities privately through GitHub:
**Security** tab of this repository → **Report a vulnerability**
(<https://github.com/LampNetCloud/lampnet-sdk/security/advisories/new>).

Do not open a public issue, pull request or discussion for a vulnerability.

Include, where possible:

- the affected component (mobile SDK function, node HTTP route, document section);
- the version or commit you tested;
- steps to reproduce, and what an attacker gains.

## What to expect

- We acknowledge the report within 7 days.
- We keep the advisory private until a fix is released, then publish it with
  credit to the reporter unless you ask to stay anonymous.
- Target for a fix or a public advisory: 90 days from the report.

## Scope

In scope: the mobile SDK and the node HTTP API described in
[`INTEGRATION.md`](INTEGRATION.md), including authentication, signature checks,
reward accounting and data confidentiality.

Please do not:

- test against nodes you do not operate, or degrade service for other users
  (no load or denial-of-service testing);
- access, change or delete data that is not yours.

---

## Báo lỗ hổng (tiếng Việt)

Báo riêng qua GitHub: thẻ **Security** của kho → **Report a vulnerability**.
Không mở issue, PR hay thảo luận công khai về lỗ hổng. Chúng tôi xác nhận đã nhận
trong 7 ngày, giữ kín tới khi có bản vá, mục tiêu vá hoặc công bố trong 90 ngày.
Không thử trên nút không phải của mình, không thử tải nặng hay làm gián đoạn dịch vụ.
