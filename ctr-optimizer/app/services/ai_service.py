"""
OpenAI Integration Service
Generates AI-powered SEO suggestions
"""

from openai import OpenAI
import os
from app.config import Config
import logging

logger = logging.getLogger(__name__)


class AIService:
    """OpenAI-powered recommendations"""

    def __init__(self):
        """Initialize OpenAI client"""
        try:
            api_key = Config.OPENAI_API_KEY
            if not api_key:
                logger.warning("⚠️  OPENAI_API_KEY not set")
                self.client = None
            else:
                self.client = OpenAI(api_key=api_key)
                logger.info("✅ OpenAI client initialized")
        except Exception as e:
            logger.error(f"OpenAI initialization failed: {str(e)}")
            self.client = None

    def generate_title_suggestions(self, page_url, current_ctr, position):
        """Generate 3 AI-powered title suggestions"""

        if not self.client:
            return ["🤖 AI service unavailable (API key not configured)"]

        try:
            prompt = f"""You are an SEO expert. A webpage at position {position:.1f} has low CTR of {current_ctr*100:.2f}%.

URL: {page_url}

Generate exactly 3 title tag suggestions (50-60 characters each):
- Include target keyword from URL
- Use power words (Best, Free, How-to, 2025)
- Create urgency or curiosity

Format: List only the 3 titles, one per line."""

            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system",
                        "content": "You are an SEO expert for CTR optimization."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=200,
                temperature=0.7,
                timeout=10
            )

            suggestions = response.choices[0].message.content.strip().split(
                '\n')
            clean_suggestions = [s.strip() for s in suggestions if s.strip()]

            return clean_suggestions[:3]  # Return only first 3

        except Exception as e:
            logger.error(f"AI suggestion error: {str(e)}")
            return [f"AI service error: {str(e)[:50]}"]

    def generate_meta_description(self, title, current_ctr):
        """Generate meta description (150-160 chars)"""

        if not self.client:
            return "AI service unavailable"

        try:
            prompt = f"""Create an engaging meta description (150-160 characters):
Title: {title}
Current CTR: {current_ctr*100:.2f}%

Include value proposition and CTA. Only output the description."""

            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=100,
                temperature=0.7,
                timeout=10
            )

            return response.choices[0].message.content.strip()

        except Exception as e:
            logger.error(f"Meta description error: {str(e)}")
            return "AI service unavailable"
