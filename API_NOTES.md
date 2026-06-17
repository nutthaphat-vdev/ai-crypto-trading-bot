# API Notes — Claude API Tips

## Token Counting (ก่อนส่งจริง ไม่เสียเงิน)

```python
import anthropic
client = anthropic.Anthropic(api_key="...")

count = client.messages.count_tokens(
    model="claude-sonnet-4-6",
    messages=[{"role": "user", "content": "ข้อความยาวมาก..."}]
)
print(count.input_tokens)  # รู้ก่อนว่าจะเสียเท่าไหร่
```

**ใช้เมื่อ:** lesson_engine สะสม lessons เยอะ → ตรวจก่อนว่า context กิน token เท่าไหร่ก่อนส่งจริง

---
