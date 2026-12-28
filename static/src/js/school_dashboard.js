/** @odoo-module **/

import { Component, onWillStart, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { loadJS } from "@web/core/assets";

const ACTORS = {
    admin: {
        tag: "school_management.admin_dashboard",
        method: "get_admin_dashboard_data",
        title: "Tableau de bord - Administration",
    },
    teacher: {
        tag: "school_management.teacher_dashboard",
        method: "get_teacher_dashboard_data",
        title: "Espace enseignant",
    },
    student: {
        tag: "school_management.student_dashboard",
        method: "get_student_dashboard_data",
        title: "Mon espace étudiant",
    },
    secretary: {
        tag: "school_management.secretary_dashboard",
        method: "get_secretary_dashboard_data",
        title: "Suivi administratif",
    },
};

class SchoolDashboard extends Component {
    static template = "school_management.Dashboard";

    setup() {
        this.orm = useService("orm");
        this.root = useRef("dashboardRoot");
        this.state = useState({
            loading: true,
            error: null,
            title: this.constructor.dashboardTitle,
            kpis: [],
            charts: [],
        });
        this.chartInstances = [];

        onWillStart(async () => {
            try {
                await loadJS("/web/static/lib/Chart/Chart.js");
                const result = await this.orm.call(
                    "school.dashboard",
                    this.constructor.dashboardMethod,
                    []
                );
                this.state.kpis = result.kpis || [];
                this.state.charts = result.charts || [];
            } catch (error) {
                console.error("School dashboard loading error:", error);
                this.state.error = "Impossible de charger les statistiques. Vérifiez les méthodes Python et les droits d'accès.";
            } finally {
                this.state.loading = false;
            }
        });

        onMounted(() => this.renderCharts());

        onWillUnmount(() => {
            this.destroyCharts();
        });
    }

    renderCharts() {
        this.destroyCharts();
        if (!this.root.el || !window.Chart) {
            return;
        }

        const canvases = this.root.el.querySelectorAll("canvas[data-chart-index]");
        canvases.forEach((canvas) => {
            const index = Number(canvas.dataset.chartIndex);
            const chartData = this.state.charts[index];
            if (!chartData) {
                return;
            }

            const chart = new window.Chart(canvas, {
                type: chartData.type || "bar",
                data: {
                    labels: chartData.labels || [],
                    datasets: [{
                        label: chartData.dataset_label || chartData.title || "",
                        data: chartData.values || [],
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: chartData.show_legend !== false },
                    },
                    scales: ["bar", "line"].includes(chartData.type || "bar")
                        ? { y: { beginAtZero: true } }
                        : {},
                },
            });
            this.chartInstances.push(chart);
        });
    }

    destroyCharts() {
        this.chartInstances.forEach((chart) => chart.destroy());
        this.chartInstances = [];
    }
}

for (const actor of Object.values(ACTORS)) {
    class ActorDashboard extends SchoolDashboard {}
    ActorDashboard.dashboardMethod = actor.method;
    ActorDashboard.dashboardTitle = actor.title;
    registry.category("actions").add(actor.tag, ActorDashboard);
}
