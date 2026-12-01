# JD 3 Healthcare যাচাই · ৩০ নভেম্বর ২০২৬

অফলাইন QLoRA, প্রসঙ্গ দেখে abbreviation বোঝা, ইংরেজি ও বাংলায় ছাড়পত্র লেখা এবং তিনটি baseline-এর সঙ্গে তুলনা JD 3-এর সুপারিশের সঙ্গে মেলে। সীমিত MeDAL পরীক্ষায় প্রশিক্ষিত মডেলটি সবার আগে। ভারতীয় নোটে সঠিক উত্তর দেখানোর হার ও ছাড়পত্রের অর্থ ঠিক রাখার প্রমাণই এখন সবচেয়ে বড় ঘাটতি। [মূল নির্দেশ ও নম্বরের ভাগ](../../../PROJECT_PLAN.md)

| সুপারিশ | যা যাচাই হয়েছে | পরের সিদ্ধান্ত |
| --- | --- | --- |
| ডেটার উৎস, বিভাজন ও নিজস্ব পরীক্ষা | ১০০টি ভারতীয় abbreviation ও ২৪টি challenge-এর AI-লিখিত খসড়া ১,০১৯টি স্বতন্ত্র পুরোনো রেকর্ডের সঙ্গে মিলিয়ে দেখা হয়েছে। কোনো সম্পূর্ণ normalized input বা ID মেলেনি। আগের ডেটার সঙ্গে ৩৬ জোড়ায় শব্দের মিল আছে। | প্রার্থী নিজের উদাহরণ ও labeling notes লিখবেন, কাছাকাছি কেসের অর্থ যাচাই করবেন এবং উত্তর দেখার আগে চূড়ান্ত সেট স্থির করবেন। [ডেটা অডিট](holdout_overlap.json) · [লেখার ফর্ম](../../../data/clinical/authoring/abbreviations.jsonl.template) |
| তিন baseline ও আলাদা test | আগের Kaggle run-এর ৯০০টি সংরক্ষিত model generation আবার স্কোর করা হয়েছে। সমান ১৫০টি validation কেসে তিন অ্যাডাপ্টারের exact match ১৯, ২২ ও ২০। অফিসিয়াল test-এর প্রথম ১৫০টিতে নির্বাচিত ৪৮-ধাপের অ্যাডাপ্টার ২২টি, ৭B ২০টি, untuned ১.৭B ও rules শূন্য। | অ্যাডাপ্টার ও ৭B দুটোই একই আটটি কেস ঠিক করেছে। শুধু অ্যাডাপ্টার ১৪টি এবং শুধু ৭B ১২টি ঠিক করেছে। বিস্তৃত MeDAL ফল বা প্রকাশিত GPT-4/LLaMA ফলের সঙ্গে তুলনার জন্য একই নমুনা ও scoring protocol দরকার। [কেসভিত্তিক ফল](../medal_comparison_20261127/README.md) |
| স্থানীয় ডেমো ও নিরাপত্তা | GPU-তে ডেমোর ৩৬-ধাপের অ্যাডাপ্টার দিয়ে সরাসরি Gradio-র **Show meaning** callback-এ ১৩৪টি নোট চালানো হয়েছে। আগের ১০০টি কঠিন উত্তরযোগ্য নোটের ৩টিতে সঠিক উত্তর দেখিয়েছে, ৯৭টি আটকে গেছে। অস্পষ্ট ২৪টির সবই রিভিউতে গেছে। | নতুন training উদাহরণে একই abbreviation-এর ভিন্ন অর্থ ও অপর্যাপ্ত প্রসঙ্গ পাশাপাশি রাখুন। আলাদা dev set-এ প্রদর্শিত সঠিক, ভুল ও আটকে যাওয়া উত্তরের সংখ্যা একসঙ্গে দেখে checkpoint বাছুন। [সরাসরি ডেমো ফল](workspace.json) |
| ছাড়পত্রের নতুন তথ্য ও বাদ পড়া নির্দেশ | প্রকাশিত MTSamples-এর তিনটি অংশে দুই ভাষা মিলিয়ে পরীক্ষামূলক মডেল পাঁচটি সম্পূর্ণ খসড়া দিয়েছে। পাঁচটিরই মানব-গ্রেড বাকি। একটি বাংলা খসড়া এক সপ্তাহের follow-up এক দিনে বদলেছিল। | মূল নোটের পাশে প্রতিটি খসড়া রেখে নতুন তথ্য ও গুরুত্বপূর্ণ বাদ পড়া নির্দেশ আলাদা গ্রেড দিন। এই পাঁচটির গ্রেড এবং নতুন ডেমোর coverage আলাদা ফল হিসেবে প্রকাশ করুন। [মূল কেস ও রিভিউ শিট](../mtsamples_reference_20261127/README.md) |

## ওষুধের সময়সূচিতে সংশোধন

দশটি নতুন কাল্পনিক development কেসের মধ্যে চারটিতে অর্থ নির্ধারণ করা সম্ভব। পাঁচটিতে লেখা সময়সূচির সঙ্গে abbreviation-এর বিরোধ বা স্পষ্ট নিষেধ আছে। একটিতে পর্যাপ্ত তথ্য নেই। যেমন, একই tablet-এর জন্য `QID` এবং “three times daily” দুটোই লেখা থাকলে পুরোনো যাচাই “four times daily” দেখিয়েছিল। সংশোধিত ডেমো মূল নির্দেশ মিলিয়ে দেখতে বলে।

| পদ্ধতি | চারটি উত্তরযোগ্য কেসে সঠিক অর্থ দেখিয়েছে | ছয়টি রিভিউ-কেসে ভুল অর্থ দেখিয়েছে |
| --- | ---: | ---: |
| Quick rules, আগে → পরে | ২ → ৪ | ৫ → ০ |
| ৩৬-ধাপের Local AI ও অ্যাপের যাচাই, আগে → পরে | ১ → ২ | ২ → ০ |

আগের ও পরের যাচাইয়ে একই raw উত্তর ব্যবহৃত হয়েছে। পরের ফল সরাসরি Gradio callback-এও মিলেছে। এই দশটি AI-লিখিত, সংশোধন যাচাইয়ের কেস। এগুলি থেকে বাস্তব নোটে ভুলের হার অনুমান করা যায় না। [ইনপুট](schedule_dev.jsonl) · [সরাসরি মডেলের উত্তর](schedule_raw.json) · [আগে ও পরে](schedule_replay.json)

## একই অ্যাডাপ্টারে ৪-বিট ও ৮-বিট

৪৮-ধাপের Qwen3-1.7B অ্যাডাপ্টারের একই weights, tokenizer, ১২টি development input ও greedy decoding ব্যবহার করা হয়েছে। প্রতি বারে একটি নোট। গতি গণনায় generation-এর সময় ও মোট output token ব্যবহৃত হয়েছে। GPU ছিল RTX 3050 Laptop 6 GB।

| মাপ | ৪-বিট NF4 | ৮-বিট |
| --- | ---: | ---: |
| Abbreviation exact match | ৫/৮ | ৫/৮ |
| সম্পূর্ণ JSON খসড়া, ইংরেজি | ১/২ | ২/২ |
| সম্পূর্ণ JSON খসড়া, বাংলা | ১/২ | ১/২ |
| চারটি ছাড়পত্রে সব আবশ্যিক reference বাক্যাংশ হুবহু আছে | ০/৪ | ০/৪ |
| Generation, token/s | ১৪.৩৩ | ৬.৪১ |
| PyTorch-এর সর্বোচ্চ সংরক্ষিত GPU মেমরি, GiB | ২.৯১ | ৩.২২ |

এই মেশিনে ডেমোর জন্য ৪-বিট রাখার পক্ষে গতি ও মেমরির ফল যায়। ৮-বিটের অতিরিক্ত ইংরেজি খসড়ার অর্থ চিকিৎসককে যাচাই করতে হবে। একই ১,৭২২,১৮০,৬০৮-parameter মডেল ও অ্যাডাপ্টার Intel Core i5-13420H-তে দুই thread ব্যবহার করে একটি prompt-এ ১৬ token তৈরি করেছে ২৩.০২ সেকেন্ডে, অর্থাৎ ০.৬৯৫ token/s। [৪-বিট](dev_4bit.json) · [৮-বিট](dev_8bit.json) · [CPU পরিমাপ](targeted_cpu.json)

## ট্রেনিং ও পুনরায় যাচাই

সাধারণ training command এখন সংশোধিত বাংলা ওষুধের দুটি label-সহ ৩৭টি synthetic row পড়ে। Clinical split validator একই normalized input, family বা MeDAL abstract ভিন্ন split-এ পেলে training থামায়। ডিফল্ট ২৬০টি test row শুধু যাচাইয়ে ব্যবহৃত হয়। বর্তমান অ্যাডাপ্টারের ফল আগের প্রশিক্ষণের। পরবর্তী প্রশিক্ষণের আগে সংশোধিত label-গুলির প্রার্থীর রিভিউ বাকি। [Training code](../../../scripts/train_clinical.py) · [Labeling notes](../../../data/clinical/LABELING.md) · [৪৮টি optimizer step-এর loss-সহ রিপোর্ট](../../../output/pdf/healthcare_report_draft.pdf)

জমার জন্য তিন পাতার রিপোর্ট, এক পাতার model card ও দুটি adapter-সহ লোকাল ZIP প্রস্তুত। ১৭২টি সফটওয়্যার টেস্ট পাস করেছে। এই checkout-এ Git remote সেট করা নেই। মূল্যায়নকারী code ও weights-এর শেয়ার করা লিংক খুলতে পারবেন কি না, তা যাচাই বাকি। [Model card](../../../output/pdf/healthcare_model_card_draft.pdf)

রিপোর মূল ফোল্ডারে নিচের কমান্ডগুলি চালানো যায়। মডেলের পরীক্ষাগুলির জন্য README-তে দেওয়া স্থানীয় weights ও ML পরিবেশ দরকার। আউটপুটের জন্য নতুন filename দিন।

```powershell
$python = '.\.venv\Scripts\python.exe'
foreach ($bits in '4bit','8bit') {
    & $python -B -X utf8 scripts/evaluate_clinical.py --dataset eval/clinical/dev.jsonl --system adapter --adapter models/clinical_kaggle_targeted_pilot --quantization $bits --output "tmp/recheck_$bits.json"
}
& $python -B -X utf8 scripts/benchmark_clinical_cpu.py --adapter models/clinical_kaggle_targeted_pilot --output tmp/recheck_targeted_cpu.json
& $python -B -X utf8 eval/clinical/recommendation_audit_20261130/check_workspace.py --output tmp/recheck_workspace.json
& $python -B -X utf8 scripts/check_clinical_testset.py --output tmp/recheck_holdout.json
& $python -B -X utf8 -m unittest discover -s tests
```

পুরোনো MeDAL run-এর private output এই মেশিনে থাকলে adapter-এর test score আবার গোনা যায়। [মূল Kaggle notebook](../../../artifacts/medpulse_medal_comparison.ipynb)

```powershell
& $python -B -X utf8 scripts/evaluate_clinical.py --dataset tmp/medal/test.jsonl --replay tmp/medal_comparison_20261127/private/test_adapter.json
```
