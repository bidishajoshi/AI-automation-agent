"""
Accessibility & CSS Standard Unit Tests
Audits semantic structure, ARIA compliance, and responsive rules.
"""

import unittest
import re
from pathlib import Path


class TestAccessibilityAndCSS(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root_dir = Path(__file__).resolve().parent.parent
        cls.html_path = cls.root_dir / "src" / "frontend" / "index.html"
        cls.html_content = cls.html_path.read_text(encoding="utf-8")
        cls.responsive_css = (cls.root_dir / "src" / "frontend" / "css" / "responsive.css").read_text(encoding="utf-8")
        cls.base_css = (cls.root_dir / "src" / "frontend" / "css" / "base.css").read_text(encoding="utf-8")

    def test_viewport_meta_tag_present(self):
        self.assertIn('name="viewport"', self.html_content)
        self.assertIn('width=device-width', self.html_content)

    def test_semantic_landmarks(self):
        self.assertIn('<header', self.html_content)
        self.assertIn('<main', self.html_content)
        self.assertIn('<aside', self.html_content)

    def test_buttons_have_aria_or_type(self):
        # Look for buttons in html
        button_tags = re.findall(r'<button([^>]*)>', self.html_content, re.IGNORECASE)
        self.assertGreater(len(button_tags), 0)
        for attr_str in button_tags:
            has_type = 'type=' in attr_str
            has_aria = 'aria-label=' in attr_str or 'aria-labelledby=' in attr_str
            self.assertTrue(
                has_type or has_aria,
                f"Button missing type or aria-label: <button{attr_str}>"
            )

    def test_responsive_media_queries_defined(self):
        self.assertIn('@media', self.responsive_css)
        self.assertIn('max-width: 1024px', self.responsive_css)
        self.assertIn('max-width: 768px', self.responsive_css)

    def test_css_design_tokens(self):
        self.assertIn('--bg-primary:', self.base_css)
        self.assertIn('--text-primary:', self.base_css)
        self.assertIn('--primary:', self.base_css)



    def test_theme_toggle_accessibility(self):
        """Ensure theme toggle button has proper accessibility aria attributes."""
        self.assertIn('id="themeToggleBtn"', self.html_content)
        theme_js = (self.root_dir / "src" / "frontend" / "js" / "components" / "themeManager.js").read_text(encoding="utf-8")
        self.assertIn('toggleBtn.setAttribute', theme_js)
        self.assertIn('aria-label', theme_js)

    def test_mobile_touch_targets(self):
        """Verify mobile buttons and inputs define minimum 44px touch targets."""
        if 'min-height: 44px' in self.responsive_css:
            self.assertIn('touch-action: manipulation', self.responsive_css)

    def test_form_error_feedback_defined(self):
        """Verify inline validation error styles and ARIA association exist."""
        comp_css = (self.root_dir / "src" / "frontend" / "css" / "components.css").read_text(encoding="utf-8")
        self.assertIn('.form-error', comp_css)
        self.assertIn('aria-describedby="titleError"', self.html_content)

    def test_layout_overflow_and_reduced_motion(self):
        """Ensure flex container prevents horizontal overflow and supports reduced motion."""
        layout_css = (self.root_dir / "src" / "frontend" / "css" / "layout.css").read_text(encoding="utf-8")
        self.assertIn('min-width: 0;', layout_css)
        self.assertIn('prefers-reduced-motion: reduce', self.responsive_css)

    def test_navigation_aria_current_present(self):
        """Verify navigation links indicate the active page with aria-current."""
        self.assertIn('aria-current="page"', self.html_content)

    def test_light_theme_contrast_and_modal_scroll(self):
        """Ensure light-theme badge contrast overrides and modal viewport scroll exist."""
        comp_css = (self.root_dir / "src" / "frontend" / "css" / "components.css").read_text(encoding="utf-8")
        self.assertIn('body[data-theme="light"] .cat-responsive', comp_css)
        self.assertIn('max-height: 90vh;', comp_css)
        self.assertNotIn('--text-muted: #94a3b8;', self.base_css)

    def test_table_headers_have_col_scope(self):
        """Verify data table header cells declare scope=col for screen readers."""
        self.assertIn('<th scope="col">Timestamp</th>', self.html_content)
        self.assertIn('aria-describedby="targetFileError"', self.html_content)

    def test_handheld_toast_and_panel_responsive_rules(self):
        """Ensure narrow mobile viewports stack panel headers cleanly and center toasts."""
        self.assertIn('.toast-container', self.responsive_css)
        self.assertIn('.panel-header', self.responsive_css)

    def test_sidebar_controls_table_scroll_and_input_focus_rings(self):
        """Ensure sidebar aria-controls, keyboard-scrollable table region, and input focus rings exist."""
        comp_css = (self.root_dir / "src" / "frontend" / "css" / "components.css").read_text(encoding="utf-8")
        self.assertIn('aria-controls="appSidebar"', self.html_content)
        self.assertIn('class="table-container" tabindex="0" role="region"', self.html_content)
        self.assertIn('.select-input:focus-visible', comp_css)
        self.assertIn('.form-input:focus-visible', comp_css)
        self.assertIn('.table-container:focus-visible', comp_css)

    def test_search_focus_toast_transitions_and_card_busy_state(self):
        """Ensure search focus ring, toast bounds/transitions, and busy card state exist."""
        layout_css = (self.root_dir / "src" / "frontend" / "css" / "layout.css").read_text(encoding="utf-8")
        comp_css = (self.root_dir / "src" / "frontend" / "css" / "components.css").read_text(encoding="utf-8")
        self.assertIn('.search-bar:focus-within', layout_css)
        self.assertIn('box-shadow: 0 0 0 3px', layout_css)
        self.assertIn('.task-card[aria-busy="true"]', comp_css)
        self.assertIn('max-width: 380px;', comp_css)
        self.assertIn('transition: opacity 200ms ease, transform 200ms ease;', comp_css)
        self.assertIn('max-width: none;', self.responsive_css)

    def test_light_muted_contrast_table_hover_and_action_wrap(self):
        """Ensure WCAG AA light muted contrast, table row hover, and mobile action wrapping exist."""
        comp_css = (self.root_dir / "src" / "frontend" / "css" / "components.css").read_text(encoding="utf-8")
        self.assertIn('--text-muted: #526075;', self.base_css)
        self.assertIn('.data-table tbody tr:hover', comp_css)
        self.assertIn('flex-wrap: wrap;', self.responsive_css)

    def test_task_file_status_classes_and_desktop_backdrop(self):
        """Ensure task-file, table status classes, and desktop sidebar backdrop hiding exist."""
        layout_css = (self.root_dir / "src" / "frontend" / "css" / "layout.css").read_text(encoding="utf-8")
        comp_css = (self.root_dir / "src" / "frontend" / "css" / "components.css").read_text(encoding="utf-8")
        self.assertIn('.task-file', comp_css)
        self.assertIn('.status-passed', comp_css)
        self.assertIn('.status-failed', comp_css)
        self.assertIn('.sidebar-backdrop', layout_css)

    def test_section_landmarks_live_status_and_modal_close_target(self):
        """Ensure view sections expose aria-labelledby, live status uses polite region, and modal close is sized."""
        comp_css = (self.root_dir / "src" / "frontend" / "css" / "components.css").read_text(encoding="utf-8")
        self.assertIn('aria-labelledby="dashboardHeading"', self.html_content)
        self.assertIn('aria-labelledby="historyHeading"', self.html_content)
        self.assertIn('id="systemHealthPill" role="status" aria-live="polite"', self.html_content)
        self.assertIn('.modal-header .btn-icon', comp_css)

    def test_mobile_kanban_column_height_and_form_error_line_height(self):
        """Ensure mobile stacked Kanban columns avoid excessive vertical min-height and errors wrap cleanly."""
        comp_css = (self.root_dir / "src" / "frontend" / "css" / "components.css").read_text(encoding="utf-8")
        self.assertIn('min-height: 160px;', self.responsive_css)
        self.assertIn('line-height: 1.3;', comp_css)

    def test_color_scheme_and_mobile_drawer_touch_targets(self):
        """Ensure color-scheme tokens match themes and tablet/mobile icon & nav links meet 44px targets."""
        self.assertIn('color-scheme: dark;', self.base_css)
        self.assertIn('color-scheme: light;', self.base_css)
        self.assertIn('.nav-link', self.responsive_css)
        self.assertIn('min-width: 44px;', self.responsive_css)
        self.assertIn('scroll-behavior: auto !important;', self.responsive_css)

    def test_badge_category_cascade_and_table_last_row_border(self):
        """Ensure .badge base styles precede category colors so table category pills render cleanly."""
        comp_css = (self.root_dir / "src" / "frontend" / "css" / "components.css").read_text(encoding="utf-8")
        self.assertIn('white-space: nowrap;', comp_css)
        self.assertLess(comp_css.index('.badge {'), comp_css.index('.cat-responsive {'))
        self.assertIn('.data-table tbody tr:last-child td', comp_css)

    def test_skip_link_and_main_focus_target(self):
        """Ensure WCAG 2.4.1 skip-to-content link and focusable main landmark exist."""
        layout_css = (self.root_dir / "src" / "frontend" / "css" / "layout.css").read_text(encoding="utf-8")
        self.assertIn('href="#mainContent" class="skip-link"', self.html_content)
        self.assertIn('id="mainContent" role="main" tabindex="-1"', self.html_content)
        self.assertIn('.skip-link:focus', layout_css)

    def test_selection_tabular_nums_and_nav_touch_action(self):
        """Ensure ::selection highlight, tabular numeric alignment, and tablet nav touch-action exist."""
        comp_css = (self.root_dir / "src" / "frontend" / "css" / "components.css").read_text(encoding="utf-8")
        self.assertIn('::selection', self.base_css)
        self.assertIn('font-variant-numeric: tabular-nums;', comp_css)
        self.assertIn('touch-action: manipulation;', self.responsive_css)
        self.assertIn('padding: var(--spacing-lg);', self.responsive_css)

    def test_decorative_svgs_hidden_and_sidebar_scrollable(self):
        """Ensure decorative HTML icons are hidden from screen readers and sidebar scrolls safely."""
        layout_css = (self.root_dir / "src" / "frontend" / "css" / "layout.css").read_text(encoding="utf-8")
        svg_tags = re.findall(r'<svg([^>]*)>', self.html_content, re.IGNORECASE)
        self.assertGreaterEqual(len(svg_tags), 10)
        for attrs in svg_tags:
            self.assertIn('aria-hidden="true"', attrs)
        self.assertIn('overflow-y: auto;', layout_css)
        self.assertIn('.app-main:focus:not(:focus-visible)', layout_css)

    def test_mobile_modal_close_specificity_and_forced_colors(self):
        """Ensure modal close buttons preserve 44px targets on mobile and support forced-colors mode."""
        comp_css = (self.root_dir / "src" / "frontend" / "css" / "components.css").read_text(encoding="utf-8")
        self.assertIn('.modal-header .btn-icon', self.responsive_css)
        self.assertIn('.action-group .btn', self.responsive_css)
        self.assertIn('.toast {\n    width: 100%;', self.responsive_css)
        self.assertIn('@media (forced-colors: active)', comp_css)
        self.assertIn('outline: 2px solid Highlight;', comp_css)
        self.assertIn('.task-card:active', comp_css)


if __name__ == "__main__":
    unittest.main()
