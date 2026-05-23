"""LLM prompt templates for various phases of the pipeline"""

SENTIMENT_ANALYSIS_PROMPT = """
You are a brand analysis expert specializing in extracting business insights from customer reviews.

Analyze the following Google Maps reviews for {business_name}, a {category} business.

REVIEWS:
{reviews}

Your task:
1. Identify common praises (what customers love most)
2. Identify pain points that a website could solve
3. Extract the unique selling proposition (USP)
4. Determine brand personality based on customer sentiment

Return your analysis in this exact JSON format:

{{
    "common_praises": ["list", "of", "praises"],
    "pain_points": ["list", "of", "pain", "points"],
    "brand_personality": "one of: 'Warm/Rustic', 'Bold/Modern', 'Professional/Formal', 'Casual/Friendly', 'Elegant/Premium'",
    "key_features": ["feature1", "feature2", "feature3"],
    "suggested_cta": "appropriate call-to-action (e.g., 'Book Online', 'View Menu', 'Schedule Service')"
}}

Focus on actionable insights that will inform website design and messaging.
"""

BRAND_GUIDELINES_PROMPT = """
You are a brand design expert creating visual guidelines based on business type and customer sentiment.

Based on the following information, create brand guidelines:

BUSINESS: {business_name}
CATEGORY: {category}
BRAND PERSONALITY: {brand_personality}
KEY FEATURES: {key_features}

Generate brand guidelines in this JSON format:

{{
    "color_palette": ["#primary_hex", "#secondary_hex", "#accent_hex"],
    "brand_voice": "description of tone (e.g., 'Friendly but professional')",
    "visual_style": "style description (e.g., 'Clean and modern with warm accents')",
    "primary_font": "Inter"
}}

Color palette should be:
- Primary: Main brand color
- Secondary: Complementary color
- Accent: Call-to-action color

Choose colors that match the brand personality and industry.
"""

OUTREACH_EMAIL_PROMPT = """
You are a professional copywriter creating personalized outreach for businesses without websites.

Write an email to {business_name} based on:

BUSINESS INFO:
- Category: {category}
- Rating: {rating}/5 with {review_count} reviews
- Phone: {phone}

ANALYSIS:
- Common praises: {praises}
- Pain points: {pain_points}
- Suggested CTA: {suggested_cta}

LANDING PAGE PREVIEW: {preview_url}

Write an email that:
1. Congratulates them on their great reputation
2. Shows empathy for their business
3. Identifies the gap (no website)
4. Provides the solution (free preview)
5. Has a clear call-to-action

Tone: Professional but friendly, not salesy
Length: 200-300 words

Include these sections:
- Subject line
- Personal greeting
- Opening with validation
- Value proposition
- Preview link
- Clear CTA
- Professional closing
"""

CONTACT_ENRICHMENT_PROMPT = """
You are enriching contact information for local businesses.

Given this business information:
- Name: {business_name}
- Address: {address}
- Phone: {phone}
- Category: {category}

Find or infer:
1. Most likely business email format
2. Possible owner name (common for this type of business)
3. Social media presence

Return in JSON format:
{{
    "email": "inferred@email.com or null",
    "owner_name": "likely owner name or null",
    "social_profiles": {{
        "instagram": "@username or null",
        "facebook": "url or null",
        "linkedin": "url or null"
    }},
    "confidence": 0.85
}}

Be conservative - only include information you're confident about.
"""