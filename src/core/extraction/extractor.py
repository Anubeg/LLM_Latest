"""
LLM Data Extractor - Extracts structured data from HTML using Azure OpenAI API.
"""

import json
from openai import AzureOpenAI
import os
from .prompt_configs import get_config


def load_llm_config(website: str = 'misumi') -> dict:
    """Loads the LLM configuration from prompt_configs.py.

    Args:
        website: The identifier for the website (e.g., 'misumi', 'nsk').

    Returns:
        A dictionary containing the LLM configuration.
    """
    return get_config(website)


def get_openai_client():
    """Gets an Azure OpenAI client.

    This function retrieves the API key and endpoint from environment variables
    or a env/local.properties file and returns an initialized AzureOpenAI client.

    Returns:
        An instance of the AzureOpenAI client.

    Raises:
        ValueError: If the API key or endpoint is not found.
    """
    api_key = os.getenv('AZURE_OPENAI_API_KEY')
    endpoint = os.getenv('AZURE_OPENAI_ENDPOINT')
    
    if not api_key or not endpoint:
        # Try multiple possible locations for the properties file
        possible_paths = [
            'env/local.properties',           # Local development
            '/app/env/local.properties',      # Docker container
            'env/dev.properties',             # Fallback to dev
            '/app/env/dev.properties',        # Docker dev
        ]
        
        for env_file in possible_paths:
            if os.path.exists(env_file):
                with open(env_file, 'r') as f:
                    for line in f:
                        if line.strip() and not line.strip().startswith('#'):
                            if line.strip().startswith('AZURE_OPENAI_API_KEY='):
                                api_key = line.split('=', 1)[1].strip()
                            elif line.strip().startswith('AZURE_OPENAI_ENDPOINT='):
                                endpoint = line.split('=', 1)[1].strip()
                if api_key and endpoint:
                    break  # Found both credentials, stop searching
    
    if not api_key or not endpoint:
        raise ValueError("AZURE_OPENAI_API_KEY and AZURE_OPENAI_ENDPOINT required. Set as environment variables or in env/local.properties file")
    
    base_url = endpoint.split('/openai/deployments/')[0] + '/' if '/openai/deployments/' in endpoint else endpoint
    api_version = endpoint.split('api-version=')[1].split('&')[0] if 'api-version=' in endpoint else "2025-01-01-preview"
    
    return AzureOpenAI(api_key=api_key, api_version=api_version, azure_endpoint=base_url)


def extract_structured_data(raw_content: str, website: str = None) -> dict:
    """Extracts structured data from HTML using an LLM.

    This function sends the HTML content to the Azure OpenAI API with a
    prompt designed to extract data based on a predefined schema. It includes
    recovery strategies for JSON parsing errors.

    Args:
        raw_content: The HTML content to extract data from.
        website: The identifier for the website (e.g., 'misumi', 'nsk', 'misumi_usa').
            If not provided, defaults to 'misumi'. Must be explicitly specified for other websites.

    Returns:
        A dictionary containing the extracted structured data, or None if
        extraction fails.
    """
    
    # Default to misumi if not specified
    if website is None:
        website = 'misumi'
        print(f"⚠️  Website not specified, defaulting to 'misumi'")
    
    client = get_openai_client()
    
    # Load LLM config from JSON file
    llm_config = load_llm_config(website)
    
    # Build prompt
    system_prompt = llm_config.get('system_prompt', 'Extract data from HTML. Return valid JSON only.')
    extraction_prompt = llm_config.get('extraction_prompt', '')
    
    # Add HTML content to prompt
    full_prompt = f"""{extraction_prompt}

### HTML CONTENT
```html
{raw_content}
```

### JSON OUTPUT SCHEMA
{json.dumps(llm_config.get('output_schema', {}), indent=2)}

Return ONLY the JSON object following the schema above.
"""
    
    # Log configuration
    if llm_config.get('extract_images'):
        print(f"🖼️  Using {website.upper()} config - extracting images from HTML")
    if llm_config.get('combine_spec_columns'):
        print(f"📊 Using {website.upper()} config - combining spec columns")
    
    try:
        deployment_name = os.getenv('AZURE_OPENAI_DEPLOYMENT', 'gpt-4o')
        response = client.chat.completions.create(
            model=deployment_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": full_prompt}
            ],
            temperature=0,
            max_tokens=16384  # Increase token limit to allow complete responses
        )
        
        content = response.choices[0].message.content.strip()
        if content.startswith("```"):
            content = content.split("```")[1].strip()
            if content.startswith("json"):
                content = content[4:].strip()
        
        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            print(f"❌ JSON parse error: {e}")
            print(f"   Content preview: {content[:200]}...")
            
            # Try multiple recovery strategies
            recovered = False
            
            # Strategy 1: Extract JSON using regex (find first { to last })
            import re
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                try:
                    data = json.loads(json_match.group())
                    print("   ✅ Recovered JSON from response (regex)")
                    recovered = True
                except json.JSONDecodeError:
                    # Strategy 2: Try to fix common JSON issues
                    json_str = json_match.group()
                    
                    # Fix unterminated strings by finding the last valid JSON object
                    try:
                        # Remove trailing incomplete content
                        for i in range(len(json_str) - 1, -1, -1):
                            try:
                                test_str = json_str[:i] + '}'
                                test_data = json.loads(test_str)
                                # Accept any valid JSON, even if incomplete
                                # The prompt should ensure completeness, but don't reject partial data
                                data = test_data
                                print("   ✅ Recovered JSON by truncating incomplete data")
                                recovered = True
                                break
                            except json.JSONDecodeError:
                                continue
                    except Exception:
                        pass
            
            if not recovered:
                print("   ❌ Failed to recover JSON after all strategies")
                return None
        
        # Ensure all required sections exist (add empty ones if missing)
        required_sections = {
            'Brand': {'brand_name_original': '', 'brand_name_common': '', 'subsidiary_cd': ''},
            'Category': {'category_name_original': '', 'category_name_common': ''},
            'Partnumber': {'part_number': '', 'part_number_type': '', 'cad_url': '', 'subsidiary_cd': '', 'partnumber_rules': '', 'series_name': '', 'environment': '', 'params': '', 'economy_flag': ''},
            'Image': {'image_alt': [], 'image_pass': []},
            'Spec': []
        }
        
        for section, default_value in required_sections.items():
            if section not in data:
                data[section] = default_value
                print(f"   ⚠️  Added missing section: {section}")
        
        # Ensure spec_type field is present for all specifications
        if 'Spec' in data and isinstance(data['Spec'], list):
            for spec in data['Spec']:
                if 'spec_type' not in spec or not spec['spec_type']:
                    spec['spec_type'] = 'Fixed'  # Default to Fixed if missing
        
        return data
    except Exception as e:
        print(f"❌ Extraction error: {e}")
        return None
