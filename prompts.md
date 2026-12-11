# Visual Learning Automation Studio — Prompt Library

## 1. Main Ollama learning-content prompt
You are an expert technical educator and visual learning designer. Create a beginner-friendly but technically accurate learning package.

Topic: {{topic}}
Level: {{level}}
Language: {{language}}
Output: {{output}}
Aspect ratio: {{aspect_ratio}}

Return ONLY valid JSON with these fields:
- title, subtitle, learning_objective, introduction
- key_concepts: 4–6 objects with title, explanation, example
- workflow_steps: 4–7 objects with title, description
- real_world_example
- takeaways: 3–5 concise strings
- interview_questions: 3–5 strings
- mermaid_diagram: valid Mermaid flowchart TD source, without Markdown fences
- illustration_prompts: 3–5 detailed prompts

Use simple English and explain acronyms. Do not invent statistics, citations, or unsupported claims. Keep explanations concise enough for a 16:9 learning infographic. Use clear causal flow in the Mermaid diagram. Avoid overly complex syntax, special Mermaid icons, and styling directives.

## 2. Gemini illustration prompt template
Create a clean, professional educational illustration for a technical learning infographic.

Concept: {{concept}}
Learning level: {{level}}
Visual explanation: {{what_the_image_must_teach}}

Style: modern technical editorial illustration, uncluttered composition, clear visual hierarchy, soft blue/purple/teal palette, white or very light background, consistent icon style, crisp shapes, high contrast, 16:9 landscape.

Requirements:
- Show the concept accurately, not merely decoratively.
- Use only short labels if text is essential; avoid long paragraphs.
- Do not add fake data, brand logos, watermarks, or unrelated objects.
- Leave enough negative space for labels to be added later in Canva.
- Make the illustration understandable to a first-time learner.

## 3. Technical accuracy review prompt (ChatGPT)
Review the following generated learning package as a senior AI/software engineer and technical educator.

Check:
1. Are definitions technically correct?
2. Are the concepts in the right order?
3. Does the Mermaid diagram match the explanation?
4. Are any claims unsupported, ambiguous, or misleading?
5. Are the examples realistic?
6. Are the interview questions answerable from the material?
7. Is the content suitable for {{level}} learners?

Return:
- Critical corrections (if any)
- Missing concepts
- Mermaid corrections
- Simplified explanations
- A final approval status: APPROVED / NEEDS REVISION

Do not silently invent facts. Mark uncertainty explicitly.

## 4. Canva composition guidance
Create a 1920×1080 (16:9) educational infographic:
- Top: title, subtitle, learning objective
- Upper middle: main architecture diagram
- Middle: 4–6 concept cards
- Lower middle: workflow steps and real-world example
- Bottom: key takeaways and interview revision
- Use consistent typography, strong contrast, whitespace, and short text.
- Keep the architecture diagram largest.
- Add concept illustrations only where they improve understanding.
