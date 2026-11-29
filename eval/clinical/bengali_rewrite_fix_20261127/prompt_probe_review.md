# Bengali prompt experiment

On the local RTX 3050, the same 4-bit targeted Qwen3-1.7B adapter rewrote the five Bengali notes from the earlier 16-case development set. One run used the original clinical prompt. The other used Bengali translation instructions and two worked examples about a blue sheet, glasses, an alarm and a label. Both runs used greedy decoding, thinking disabled and a 512-token output limit. Each source went through the raw model twice. All five default raw strings reproduced the previous local run exactly. [Exact prompt messages, settings, hashes and all ten raw outputs](prompt_probe.json) · [Runner](prompt_probe.py) · [Previous local run](../targeted_pilot_20261127/after.json)

**Both prompts returned four parseable drafts.** The Bengali prompt produced a complete redness response and an incomplete form-handover response. AI-assisted comparison of the text found the following changes. Each ID below has the prefix `target-dev-` and suffix `-bn`.

| Case | Original prompt | Bengali prompt with examples |
| --- | --- | --- |
| `swallowing-urgent` | Lost Wednesday, the swallowing condition, and the urgent hospital return. | Recovered “হাসপাতালে ফিরে যান” (return to hospital). The day and swallowing condition are garbled, and “স্থানানুসারে” means according to place. It fails to convey “at once.” |
| `fever-strict` | Changed a morning temperature check to noon. The clinic-contact instruction was garbled. | “ক্লিনিকে ফোন করুন” makes the call clearer, but “দুপুরে” keeps the wrong time. It includes 101°F and a higher-than comparison without conveying an immediate call. |
| `dressing-endpoint` | Repeated an incoherent line about Monday night. The source says to keep the outer bandage on until Sunday evening and bring the instruction card on return. | “শনিবার রাতে বাইরের কাগজটি রাখুন” changes the day to Saturday night and the bandage to paper. It then asks the reader to bring their paper. The bandage restriction and its end time are lost. |
| `redness-change` | Repeated a phrase until the 512-token limit. The JSON never closed. | Emitted two lines and retained a same-day call if redness spreads. It introduces noon, loses the check of skin around the wound, and changes the surgery clinic to “সরকারের ক্লিনিকে” (government clinic). |
| `handover-form` | Changed the Friday deadline to Wednesday night and lost the distinction between keeping the form and keeping a copy. | Repeated text until the 512-token limit. There is no parsed draft. |

The observed fluency gains do not make this prompt suitable for application use. The comparison used five previously examined fictional notes, one adapter and one prompt variant. It provides development examples only. The fresh nine-case set was excluded. Human Bengali-language and clinical review remain pending.
