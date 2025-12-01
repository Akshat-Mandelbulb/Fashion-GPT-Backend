import httpx
from config import settings
from typing import Dict, List
import logging
import json

logger = logging.getLogger(__name__)


class AzureVisionService:
    """Handle Azure Function-based image analysis with async support"""
    
    # Azure Function endpoint for comprehensive image analysis
    AZURE_FUNCTION_URL = "https://analysisimages-ada4d9ekc6g4a7hf.centralindia-01.azurewebsites.net/api/analyze-image"
    
    def __init__(self):
        pass
    
    async def analyze_fashion_image_async(self, image_url: str) -> Dict:
        """
        Analyze fashion image using Azure Function (async)
        
        Args:
            image_url: SAS URL to the image in blob storage
            
        Returns:
            Dictionary with detailed analysis results
        """
        try:
            logger.info(f"🚀 Calling Azure Function for async image analysis...")
            logger.info(f"   Image URL: {image_url}")
            
            # Make async HTTP POST request to Azure Function
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    self.AZURE_FUNCTION_URL,
                    headers={"Content-Type": "application/json"},
                    json={"image_url": image_url}
                )
                
                logger.info(f"   Azure Function response status: {response.status_code}")
                
                if response.status_code == 200:
                    azure_result = response.json()
                    logger.info(f"✅ Azure Function analysis completed successfully")
                    
                    # Extract the analysis text from Azure Function response
                    analysis_text = azure_result.get('analysis', '')
                    logger.info(f"   Analysis text length: {len(analysis_text)} chars")
                    
                    # Parse the analysis text into structured metadata
                    parsed_result = self._parse_azure_function_response(analysis_text)
                    logger.info(f"   Parsed - Tags: {len(parsed_result.get('tags', []))}, Colors: {len(parsed_result.get('colors', []))}")
                    
                    return parsed_result
                else:
                    logger.error(f"❌ Azure Function returned error status: {response.status_code}")
                    logger.error(f"   Response: {response.text}")
                    return self._get_fallback_analysis()
                    
        except Exception as e:
            logger.error(f"❌ Error calling Azure Function: {str(e)}")
            logger.error(f"   Image URL: {image_url}")
            logger.exception("Full traceback:")
            return self._get_fallback_analysis()
    
    def _parse_azure_function_response(self, analysis_text: str) -> Dict:
        """Parse Azure Function analysis text into structured metadata"""
        analysis_lower = analysis_text.lower()
        
        # Extract item type and category
        item_types = ['sherwani', 'kurta', 'dress', 'shirt', 'pants', 'jacket', 'skirt', 'coat', 'sweater', 
                      'blouse', 'jeans', 'shoes', 'bag', 'accessory', 'top', 'bottom', 'churidar', 'saree', 
                      'lehenga', 'suit', 'blazer']
        item_type = next((t for t in item_types if t in analysis_lower), 'clothing')
        
        category_map = {
            'dress': 'dresses', 'skirt': 'dresses', 'saree': 'dresses', 'lehenga': 'dresses',
            'shirt': 'tops', 'blouse': 'tops', 'sweater': 'tops', 'top': 'tops', 'kurta': 'tops',
            'pants': 'bottoms', 'jeans': 'bottoms', 'bottom': 'bottoms', 'churidar': 'bottoms',
            'jacket': 'outerwear', 'coat': 'outerwear', 'blazer': 'outerwear', 'sherwani': 'outerwear',
            'shoes': 'footwear',
            'bag': 'accessories', 'accessory': 'accessories'
        }
        category = category_map.get(item_type, 'clothing')
        
        # Extract colors from analysis
        colors = self._extract_colors_from_text(analysis_text)
        
        # Extract style
        styles = ['traditional', 'ethnic', 'casual', 'formal', 'business', 'sporty', 'elegant', 
                  'vintage', 'modern', 'athletic', 'contemporary', 'minimalistic']
        style = next((s for s in styles if s in analysis_lower), 'casual')
        
        # Extract season
        seasons = ['spring', 'summer', 'fall', 'winter', 'all-season']
        season = next((s for s in seasons if s in analysis_lower), 'all-season')
        
        # Extract occasion
        occasions = ['wedding', 'formal', 'traditional', 'cultural', 'religious', 'casual', 
                     'business', 'party', 'sports', 'everyday', 'work', 'workout', 'festive']
        occasion = next((o for o in occasions if o in analysis_lower), 'casual')
        
        # Extract material
        materials = ['silk', 'cotton', 'wool', 'leather', 'denim', 'polyester', 'linen', 
                     'satin', 'velvet', 'chiffon', 'blend', 'blended']
        material = next((m for m in materials if m in analysis_lower), 'unknown')
        
        # Extract tags from key phrases
        tags = self._extract_tags_from_analysis(analysis_text)
        
        # Create description (use first 250 chars of analysis)
        description = analysis_text[:250].strip() + "..." if len(analysis_text) > 250 else analysis_text.strip()
        
        return {
            "description": description,
            "detailed_description": analysis_text,  # Store full analysis
            "tags": tags,
            "colors": colors,
            "item_type": item_type,
            "category": category,
            "style": style,
            "season": season,
            "occasion": occasion,
            "material": material,
            "brand": "unknown"
        }
    
    def _extract_colors_from_text(self, text: str) -> List[str]:
        """Extract color mentions from analysis text"""
        color_keywords = [
            'red', 'blue', 'green', 'yellow', 'black', 'white', 'gray', 'grey',
            'brown', 'pink', 'purple', 'orange', 'beige', 'navy', 'cream',
            'gold', 'silver', 'maroon', 'turquoise', 'khaki', 'denim', 'peach',
            'lavender', 'mint', 'coral', 'charcoal', 'ivory', 'tan', 'burgundy'
        ]
        
        text_lower = text.lower()
        colors = []
        for color in color_keywords:
            if color in text_lower and color not in colors:
                colors.append(color)
        
        return colors[:10]  # Return up to 10 colors
    
    def _extract_tags_from_analysis(self, text: str) -> List[str]:
        """Extract key fashion tags from analysis text"""
        tag_keywords = [
            'dress', 'shirt', 'pants', 'jacket', 'skirt', 'coat', 'sweater', 'sherwani', 'kurta',
            'traditional', 'ethnic', 'casual', 'formal', 'elegant', 'modern', 'vintage', 'classic',
            'oversized', 'fitted', 'loose', 'tight', 'flowy', 'tailored', 'structured',
            'cotton', 'silk', 'denim', 'leather', 'wool', 'blend', 'blended',
            'striped', 'floral', 'solid', 'pattern', 'print', 'embroidered', 'embellishments',
            'button', 'zipper', 'pocket', 'sleeve', 'collar', 'pleated',
            'wedding', 'festive', 'cultural', 'religious', 'minimalistic'
        ]
        
        text_lower = text.lower()
        tags = []
        for tag in tag_keywords:
            if tag in text_lower and tag not in tags:
                tags.append(tag)
        
        return tags[:20]  # Return up to 20 tags
    
    def _get_fallback_analysis(self) -> Dict:
        """Return fallback analysis when Azure Function fails"""
        return {
            "description": "Fashion item",
            "detailed_description": "Fashion item - analysis pending",
            "tags": ["fashion", "clothing"],
            "colors": [],
            "item_type": "clothing",
            "category": "clothing",
            "style": "casual",
            "season": "all-season",
            "occasion": "casual",
            "material": "unknown",
            "brand": "unknown"
        }
    
    def extract_fashion_metadata(self, analysis: Dict, filename: str) -> Dict:
        """Extract fashion metadata from analysis (already parsed)"""
        return {
            'item_type': analysis.get('item_type', 'clothing'),
            'category': analysis.get('category', 'clothing'),
            'style': analysis.get('style', 'casual'),
            'season': analysis.get('season', 'all-season'),
            'occasion': analysis.get('occasion', 'casual'),
            'material': analysis.get('material', 'unknown'),
            'brand': analysis.get('brand', 'unknown')
        }