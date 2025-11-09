"""
Complete CTR Analysis Routes - SCIENTIFIC VERSION
NO OAUTH REQUIRED - Simplified, focused on CSV upload and analysis only
FLEXIBLE VERSION - Works with ANY dataset structure
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app
import pandas as pd
import numpy as np  # ✅ IMPORT AT THE TOP OF FILE
import os
from werkzeug.utils import secure_filename
from app.config import Config
from datetime import datetime
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

main_bp = Blueprint('main', __name__)


# ═══════════════════════════════════════════════════════════════════════════
# HELPER FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════════

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS


def intelligently_map_columns(df):
    """
    AUTO-DETECT and map CSV columns - FLEXIBLE VERSION
    Works with ANY dataset structure

    Returns:
        tuple: (success: bool, mapped_df: DataFrame, mapping: dict, error_message: str)
    """

    try:
        # Normalize column names for matching
        df_normalized = df.copy()
        df_normalized.columns = [
            col.lower().strip().replace(' ', '_').replace('-', '_')
            for col in df.columns
        ]

        logger.info(f"📋 Original columns: {list(df.columns)}")
        logger.info(f"🔍 Normalized columns: {list(df_normalized.columns)}")

        # Define column patterns - more flexible
        COLUMN_MAPPING = {
            'page': [
                'page', 'url', 'page url', 'page_url', 'pageurl',
                'query', 'search query', 'keyword',
                'page path', 'page-url', 'uri', 'path', 'page_title',
                'title', 'search_query', 'page_path'
            ],
            'clicks': [
                'click', 'clicks', 'user clicks', 'user_clicks', 'userclicks',
                'total clicks', 'totalclicks', 'total_clicks', 'ctr clicks',
                'click count', 'clickcount', 'click_through', 'ctr_clicks',
                'user_click', 'total_click'
            ],
            'impressions': [
                'impression', 'impressions', 'total impressions', 'total_impressions',
                'totalimpressions', 'imp', 'views', 'total views', 'totalviews',
                'search impressions', 'search_impressions', 'impression count',
                'total_impression', 'search_impression'
            ],
            'ctr': [
                'ctr', 'click through rate', 'click-through rate', 'clickthrough rate',
                'ctr %', 'ctr%', 'ctr_percent', 'ctr percentage', 'click rate',
                'clickrate', 'click_rate', 'ctr_rate', 'conversion_rate',
                'click_through_rate', 'clickthroughrate', 'engagement_rate'
            ],
            'position': [
                'position', 'avg position', 'avg_position', 'avgposition',
                'average position', 'average_position', 'averageposition',
                'pos', 'rank', 'ranking', 'average rank', 'avg rank', 'avg_rank',
                'serp_position', 'serp position', 'avg_pos', 'average_pos'
            ]
        }

        # Map columns - use substring matching for flexibility
        mapping = {}

        for required_col, variations in COLUMN_MAPPING.items():
            normalized_variations = [
                v.lower().replace(' ', '_').replace('-', '_')
                for v in variations
            ]

            # Try exact match first
            for original_col, normalized_col in zip(df.columns, df_normalized.columns):
                if normalized_col in normalized_variations:
                    mapping[required_col] = original_col
                    logger.info(
                        f"✅ Exact match found: '{required_col}' → '{original_col}'")
                    break

            # If no exact match, try substring match
            if required_col not in mapping:
                for original_col, normalized_col in zip(df.columns, df_normalized.columns):
                    if any(var in normalized_col for var in normalized_variations):
                        mapping[required_col] = original_col
                        logger.info(
                            f"✅ Substring match found: '{required_col}' → '{original_col}'")
                        break

        # Check if we found enough columns
        required_cols = ['page', 'clicks', 'impressions', 'ctr', 'position']
        found_cols = len([col for col in required_cols if col in mapping])

        logger.info(
            f"📊 Found {found_cols}/5 required columns: {list(mapping.keys())}")

        # If less than 3 columns, but we have some, still proceed (ML service will handle)
        if found_cols < 3:
            error_msg = f"Only found {found_cols} required columns. Need at least 3. "\
                f"Available: {', '.join(df.columns)}. Mapped: {', '.join(mapping.keys())}"
            logger.warning(f"⚠️  {error_msg}")
            # Return partial mapping for ML service to handle
            if len(mapping) > 0:
                rename_dict = {v: k for k, v in mapping.items()}
                df_mapped = df.rename(columns=rename_dict)
                return True, df_mapped, mapping, ""
            else:
                return False, None, mapping, error_msg

        # Rename columns to standard names
        rename_dict = {v: k for k, v in mapping.items()}
        df_mapped = df.rename(columns=rename_dict)

        logger.info(f"✅ All critical columns mapped successfully!")
        return True, df_mapped, mapping, ""

    except Exception as e:
        error_msg = f"Column mapping error: {str(e)}"
        logger.error(f"❌ {error_msg}")
        return False, None, {}, error_msg


def validate_and_convert_data(df):
    """
    Validate data types and convert to proper formats

    Returns:
        tuple: (success: bool, cleaned_df: DataFrame, error_message: str)
    """

    try:
        # Make a copy to avoid warnings
        df = df.copy()

        # Check if we have the columns we need
        required = ['page', 'clicks', 'impressions', 'ctr', 'position']
        missing = [col for col in required if col not in df.columns]

        if missing:
            logger.warning(
                f"⚠️  Missing columns: {missing}. Will use available data.")

        # PAGE - convert to string
        if 'page' in df.columns:
            df['page'] = df['page'].astype(str).str.strip()
        else:
            df['page'] = [f"Row_{i}" for i in range(len(df))]
            logger.warning("Using default page names")

        # CLICKS - convert to numeric
        if 'clicks' in df.columns:
            df['clicks'] = pd.to_numeric(df['clicks'], errors='coerce')
        else:
            df['clicks'] = 0
            logger.warning("Setting clicks to 0")

        # IMPRESSIONS - convert to numeric
        if 'impressions' in df.columns:
            df['impressions'] = pd.to_numeric(
                df['impressions'], errors='coerce')
        else:
            df['impressions'] = 1
            logger.warning("Setting impressions to 1")

        # CTR - handle percentages and decimals
        if 'ctr' in df.columns:
            ctr_series = df['ctr'].astype(str).str.replace('%', '').str.strip()
            df['ctr'] = pd.to_numeric(ctr_series, errors='coerce')

            # Convert percentage to decimal if needed
            if not df['ctr'].empty and df['ctr'].max() > 1:
                logger.warning(
                    "⚠️  CTR > 1 detected, converting percentage to decimal")
                df['ctr'] = df['ctr'] / 100
        else:
            # Calculate CTR from clicks/impressions
            df['ctr'] = df['clicks'] / df['impressions']
            logger.warning("Calculated CTR from clicks/impressions")

        # POSITION - convert to numeric
        if 'position' in df.columns:
            df['position'] = pd.to_numeric(df['position'], errors='coerce')
        else:
            df['position'] = 50
            logger.warning("Setting position to default 50")

        # Replace infinite values with NaN
        df = df.replace([float('inf'), float('-inf')], float('nan'))

        # Remove rows with critical missing values
        initial_rows = len(df)

        # Keep only rows with valid page, clicks, impressions, ctr, position
        df = df.dropna(
            subset=['page', 'clicks', 'impressions', 'ctr', 'position'])
        removed_rows = initial_rows - len(df)

        if removed_rows > 0:
            logger.warning(
                f"⚠️  Removed {removed_rows} rows with invalid data")

        if len(df) == 0:
            return False, None, "All rows contain invalid data"

        # Ensure numeric columns are actually numeric
        df['clicks'] = df['clicks'].fillna(0).astype(float)
        df['impressions'] = df['impressions'].fillna(1).astype(float)
        df['ctr'] = df['ctr'].fillna(0).astype(float)
        df['position'] = df['position'].fillna(50).astype(float)

        logger.info(
            f"✅ Data validation passed. {len(df)} valid rows remaining")
        return True, df, ""

    except Exception as e:
        error_msg = f"Data validation error: {str(e)}"
        logger.error(f"❌ {error_msg}")
        import traceback
        traceback.print_exc()
        return False, None, error_msg


# ═══════════════════════════════════════════════════════════════════════════
# ROUTES
# ═══════════════════════════════════════════════════════════════════════════

@main_bp.route('/')
def home():
    """Landing page"""
    return render_template('home.html')


@main_bp.route('/upload', methods=['GET', 'POST'])
def upload():
    """CSV upload with intelligent column detection - FLEXIBLE VERSION"""

    if request.method == 'POST':
        # Validation
        if 'file' not in request.files:
            flash('❌ No file selected', 'error')
            return redirect(request.url)

        file = request.files['file']

        if file.filename == '':
            flash('❌ Empty file selected', 'error')
            return redirect(request.url)

        if not allowed_file(file.filename):
            flash('❌ Only CSV files allowed', 'error')
            return redirect(request.url)

        try:
            # Save temporarily
            filename = secure_filename(file.filename)
            filepath = os.path.join(Config.UPLOAD_FOLDER, filename)
            file.save(filepath)

            logger.info(f"✅ File saved: {filepath}")

            try:
                # Read CSV with flexible parsing
                df = pd.read_csv(filepath, encoding='utf-8',
                                 on_bad_lines='skip')
                logger.info(
                    f"✅ CSV loaded: {len(df)} rows, {len(df.columns)} columns")

                if df.empty or len(df.columns) == 0:
                    flash('❌ CSV file is empty', 'error')
                    os.remove(filepath)
                    return redirect(request.url)

                # Auto-detect and map columns
                logger.info(
                    "🤖 Starting intelligent column detection (FLEXIBLE MODE)...")
                success, df_mapped, mapping, error_msg = intelligently_map_columns(
                    df)

                if not success and len(mapping) == 0:
                    flash(f'❌ {error_msg}', 'error')
                    os.remove(filepath)
                    return redirect(request.url)

                df = df_mapped
                logger.info(
                    f"✅ Columns mapped! Mapped: {list(mapping.keys())}")

                # Validate data
                logger.info("🔄 Validating data types...")
                success, df, error_msg = validate_and_convert_data(df)

                if not success:
                    flash(f'❌ {error_msg}', 'error')
                    os.remove(filepath)
                    return redirect(request.url)

                # Store in session
                session['page_data'] = df.to_dict('records')
                session['data_source'] = 'csv'
                session['upload_timestamp'] = datetime.now().isoformat()
                session.modified = True

                logger.info(f"✅ Data stored in session: {len(df)} records")

                # Cleanup
                os.remove(filepath)

                flash(
                    f'✅ Uploaded & ready to analyze {len(df)} pages!', 'success')
                return redirect(url_for('main.analyze'))

            except pd.errors.EmptyDataError:
                flash('❌ CSV file is empty or corrupted', 'error')
                os.remove(filepath)
                return redirect(request.url)

            except pd.errors.ParserError as e:
                flash(f'❌ CSV parsing error: {str(e)}', 'error')
                logger.error(f"Parser error: {str(e)}")
                os.remove(filepath)
                return redirect(request.url)

            except Exception as e:
                flash(f'❌ Error reading CSV: {str(e)}', 'error')
                logger.error(f"Error: {str(e)}", exc_info=True)
                if os.path.exists(filepath):
                    os.remove(filepath)
                return redirect(request.url)

        except Exception as e:
            flash(f'❌ Upload error: {str(e)}', 'error')
            logger.error(f"Upload error: {str(e)}")
            return redirect(request.url)

    return render_template('upload.html')


@main_bp.route('/analyze')
def analyze():
    """ML Analysis and scientific recommendations"""

    if 'page_data' not in session:
        flash('❌ No data to analyze. Please upload a CSV first.', 'error')
        return redirect(url_for('main.home'))

    try:
        from app.services.ml_service import MLAnalyzer
        from app.services.ai_service import AIService

        # Prepare data
        df = pd.DataFrame(session['page_data'])
        logger.info(f"📊 Analyzing {len(df)} pages...")

        # Generate timestamp for report
        analysis_timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        upload_timestamp = session.get('upload_timestamp', 'Unknown')

        try:
            # Parse ISO format to readable format
            upload_time = datetime.fromisoformat(upload_timestamp)
            upload_timestamp = upload_time.strftime('%Y-%m-%d %H:%M:%S')
        except:
            pass

        # ML Analysis
        analyzer = MLAnalyzer(df)
        underperformers = analyzer.predict_expected_ctr()
        logger.info(f"🔍 Found {len(underperformers)} underperformers")

        if len(underperformers) == 0:
            flash(
                '✅ All pages performing well or insufficient data for analysis!', 'info')
            return redirect(url_for('main.home'))

        # Generate recommendations
        max_recs = current_app.config.get('MAX_RECOMMENDATIONS', 20)
        recommendations = analyzer.generate_recommendations(
            underperformers.head(max_recs)
        )
        logger.info(f"💡 Generated {len(recommendations)} recommendations")

        # Calculate summary statistics
        summary_stats = {
            'total_analyzed': len(df),
            'critical_issues': len([r for r in recommendations if 'CRITICAL' in r.get('priority_level', '')]),
            'total_potential_clicks': sum([r.get('potential_clicks_monthly', 0) for r in recommendations]),
            'total_potential_revenue': sum([
                float(r.get('potential_revenue_monthly', '$0').replace(
                    '$', '').replace(',', ''))
                for r in recommendations
            ]),
            'average_ctr_gap': np.mean([
                float(r.get('ctr_gap_percentage', '0').replace('%', ''))
                for r in recommendations
            ]) if recommendations else 0
        }

        # Optional AI suggestions
        ai_limit = current_app.config.get('AI_SUGGESTION_LIMIT', 5)
        if ai_limit > 0:
            try:
                ai_service = AIService()
                for idx, rec in enumerate(recommendations[:ai_limit]):
                    if rec.get('page'):
                        try:
                            ctr_value = rec.get('ctr_percentage', '0%')
                            if isinstance(ctr_value, str):
                                ctr_value = float(
                                    ctr_value.replace('%', '')) / 100

                            position_value = rec.get('position', '50')
                            if isinstance(position_value, str):
                                position_value = float(position_value)

                            rec['ai_suggestions'] = ai_service.generate_title_suggestions(
                                page_url=rec['page'],
                                current_ctr=ctr_value,
                                position=position_value
                            )
                            logger.info(f"🤖 AI suggestions for {rec['page']}")
                        except Exception as ai_err:
                            logger.warning(
                                f"AI suggestion error for {rec['page']}: {str(ai_err)}")
                            rec['ai_suggestions'] = []
            except Exception as e:
                logger.warning(f"⚠️  AI service unavailable: {str(e)}")

        return render_template(
            'results.html',
            recommendations=recommendations,
            total_pages=len(df),
            data_source=session.get('data_source', 'csv'),
            analysis_timestamp=analysis_timestamp,
            upload_timestamp=upload_timestamp,
            summary_stats=summary_stats
        )

    except Exception as e:
        flash(f'❌ Analysis error: {str(e)}', 'error')
        logger.error(f"Analysis error: {str(e)}", exc_info=True)
        import traceback
        traceback.print_exc()
        return redirect(url_for('main.home'))
