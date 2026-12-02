# Sources informing the 2 December parser changes

These sources inform software constraints. They do not validate any patient-facing output or supply missing prescription facts.

- ISMP, *List of Error-Prone Abbreviations, Symbols, and Dose Designations*, April 2024: https://www.ismp.org/system/files/resources/2024-04/ISMP_ErrorProneAbbreviation_List.pdf . Ambiguous shorthand such as D/C and confused frequency abbreviations motivates spelling out recognized words and withholding uncertain forms. The parser does not guess OD or missing units.
- Joint Commission, standards FAQ 000001229: https://www.jointcommission.org/en-us/knowledge-library/support-center/standards-interpretation/standards-faqs/000001229 . Its discussion of prohibited medication abbreviations supports keeping full words in rendered instructions; this prototype does not claim standards certification.
- AHRQ, *Strategy 4: Care Transitions From Hospital to Home: IDEAL Discharge Planning*, implementation handbook: https://www.ahrq.gov/sites/default/files/wysiwyg/professionals/systems/hospital/engagingfamilies/strategy4/Strat4_Implement_Hndbook_508_v2.pdf . Plain-language communication, medication reconciliation and checking understanding are distinct requirements. Numeric preservation and automated tests cannot substitute for clinical review or comprehension testing.
- Hugging Face Transformers, bitsandbytes documentation, v4.56.2: https://huggingface.co/docs/transformers/v4.56.2/en/quantization/bitsandbytes . The existing NF4 four-bit loader was reused for the pinned larger-model comparison; no new quantization library or global runtime setting was introduced.

Consulted on 2 December 2026. Development choices: full-clause matching; whole-note withholding on unsupported content; explicit `then` transitions; no dose calculation; no inferred route/unit; preserve numeric tokens and their order; record model output separately from source-template output. Research is not an independent doctor review.
